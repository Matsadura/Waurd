"""Tests for the /users endpoints."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import pytest
from conftest import PASSWORD
from sqlalchemy import delete

from backend.core.config import settings
from backend.core.email import get_email_sender
from backend.core.exceptions import BadGatewayException
from backend.main import app
from backend.core.session_store import RedisSessionStore
from backend.models import Match, MatchStatus, OAuthProvider, User, UserStats
from backend.ws import chat_ws


def user_uuid(user: User) -> str:
    return str(uuid.UUID(bytes=user.id))


@dataclass
class FakeSender:
    """Keeps the email change links instead of mailing them."""

    links: dict[str, str] = field(default_factory=dict)
    fail: bool = False
    is_configured: bool = True

    async def send_email_change_link(self, recipient, link):
        if self.fail:
            raise BadGatewayException("Could not send the email")
        self.links[recipient] = parse_qs(urlparse(link).query)["token"][0]


@pytest.fixture(autouse=True)
def mail() -> FakeSender:
    sender = FakeSender()
    app.dependency_overrides[get_email_sender] = lambda: sender
    return sender


class ClosableSocket:
    closed = False

    async def close(self, code: int = 1000) -> None:
        self.closed = code == chat_ws.SIGNED_OUT  # don't reconnect: signed out


def update_payload(**overrides):
    return {
        "username": "renamed",
        "email": "renamed@example.com",
        "password": "BrandNewPassw0rd!",
        "current_password": PASSWORD,
        **overrides,
    }


class TestSessionAuthentication:
    """Authentication behaviour shared by every protected endpoint."""

    async def test_no_cookie_is_unauthorized(self, client):
        response = await client.get("/users/me")

        assert response.status_code == 401
        assert response.json() == {"detail": "Authentication required"}

    async def test_unknown_session_is_unauthorized(self, client):
        client.cookies.set("session_id", "made-up-session")

        response = await client.get("/users/me")

        assert response.status_code == 401
        assert response.json() == {"detail": "Session expired or invalid"}

    async def test_session_of_deleted_user_is_unauthorized(
        self, alice_client, alice, session_maker
    ):
        async with session_maker() as session:
            await session.execute(delete(User).where(User.id == alice.id))
            await session.commit()

        response = await alice_client.get("/users/me")

        assert response.status_code == 401
        assert response.json() == {"detail": "User not found"}

    async def test_activity_renews_session_ttl(self, alice_client, redis):
        session_key = f"session:{alice_client.cookies['session_id']}"
        await redis.expire(session_key, 10)

        await alice_client.get("/users/me")

        assert await redis.ttl(session_key) > 10

    async def test_get_requests_do_not_need_csrf(self, alice_client):
        del alice_client.headers["X-CSRF-Token"]

        response = await alice_client.get("/users/me")

        assert response.status_code == 200


class TestGetMe:
    async def test_returns_the_current_user(self, alice_client, alice):
        response = await alice_client.get("/users/me")

        assert response.status_code == 200
        body = response.json()
        assert body["id"] == user_uuid(alice)
        assert body["username"] == "alice"
        assert body["email"] == "alice@example.com"

    async def test_does_not_expose_sensitive_columns(self, alice_client):
        response = await alice_client.get("/users/me")

        # role, XP and has_password were added later; the rest must match exactly.
        assert set(response.json()) - {
            "has_password",
            "role",
            "xp",
            "level",
            "xp_into_level",
            "xp_for_next_level",
        } == {
            "id",
            "username",
            "email",
            "avatar_url",
            "created_at",
            "updated_at",
        }

    async def test_says_whether_the_account_has_a_password(
        self, alice_client, alice, session_maker
    ):
        assert (await alice_client.get("/users/me")).json()["has_password"] is True

        async with session_maker() as session:
            stored = await session.get(User, alice.id)
            stored.password_hash = None  # a Google-only account
            await session.commit()

        assert (await alice_client.get("/users/me")).json()["has_password"] is False

    async def test_setting_a_first_password_turns_has_password_on(
        self, alice_client, alice, session_maker
    ):
        async with session_maker() as session:
            stored = await session.get(User, alice.id)
            stored.password_hash = None
            await session.commit()

        response = await alice_client.patch(
            "/users/me", json={"password": "BrandNewPassw0rd!"}
        )

        assert response.json()["has_password"] is True

    async def test_shows_xp_and_level(self, alice_client, alice, session_maker):
        async with session_maker() as db:
            user = await db.get(User, alice.id)
            user.xp, user.level = 250, 2
            await db.commit()

        me = (await alice_client.get("/users/me")).json()
        profile = (await alice_client.get(f"/users/{user_uuid(alice)}")).json()

        # level 1 takes 100 XP, so 150 of the 200 that level 2 needs
        expected = {
            "xp": 250,
            "level": 2,
            "xp_into_level": 150,
            "xp_for_next_level": 200,
        }
        assert {key: me[key] for key in expected} == expected
        assert {key: profile[key] for key in expected} == expected


class TestUpdateMe:
    async def test_updates_profile(self, alice_client, alice, session_maker, mail):
        response = await alice_client.patch(
            "/users/me",
            json=update_payload(),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["id"] == user_uuid(alice)
        assert body["username"] == "renamed"
        # the new email waits for its link
        assert body["email"] == "alice@example.com"
        assert "renamed@example.com" in mail.links
        async with session_maker() as session:
            stored = await session.get(User, alice.id)
        assert stored.username == "renamed"
        assert stored.email == "alice@example.com"

    async def test_new_password_replaces_old_one(self, alice_client, client):
        await alice_client.patch("/users/me", json=update_payload())

        old = await client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": PASSWORD},
        )
        new = await client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "BrandNewPassw0rd!"},
        )

        assert old.status_code == 401
        assert new.status_code == 200

    async def test_revokes_all_of_the_users_sessions(self, login_as, alice):
        first = await login_as(alice)
        second = await login_as(alice)

        await first.patch("/users/me", json=update_payload())

        assert (await first.get("/users/me")).status_code == 401
        assert (await second.get("/users/me")).status_code == 401

    async def test_keeps_other_users_sessions(self, alice_client, bob_client):
        await alice_client.patch("/users/me", json=update_payload())

        assert (await bob_client.get("/users/me")).status_code == 200

    async def test_keeping_own_username_and_email_is_allowed(self, alice_client, alice):
        response = await alice_client.patch(
            "/users/me",
            json=update_payload(username=alice.username, email=alice.email),
        )

        assert response.status_code == 200

    async def test_taken_username_is_rejected(self, alice_client, bob):
        response = await alice_client.patch(
            "/users/me",
            json=update_payload(username=bob.username),
        )

        assert response.status_code == 409
        assert response.json() == {"detail": "Username already taken."}
        assert (await alice_client.get("/users/me")).json()["username"] == "alice"

    async def test_taken_email_is_rejected(self, alice_client, bob):
        response = await alice_client.patch(
            "/users/me",
            json=update_payload(email=bob.email),
        )

        assert response.status_code == 409
        assert response.json() == {"detail": "Email already registered."}

    async def test_rejected_update_keeps_the_session(self, alice_client, bob):
        await alice_client.patch("/users/me", json=update_payload(email=bob.email))

        assert (await alice_client.get("/users/me")).status_code == 200

    async def test_invalid_field_is_rejected(self, alice_client):
        response = await alice_client.patch(
            "/users/me",
            json=update_payload(username="ab"),
        )

        assert response.status_code == 422
        assert response.json() == {"detail": "Username must be at least 3 characters."}

    async def test_requires_authentication(self, anon_with_csrf):
        response = await anon_with_csrf.patch("/users/me", json=update_payload())

        assert response.status_code == 401

    async def test_requires_csrf_token(self, alice_client):
        del alice_client.headers["X-CSRF-Token"]

        response = await alice_client.patch("/users/me", json=update_payload())

        assert response.status_code == 403
        assert (await alice_client.get("/users/me")).json()["username"] == "alice"

    async def test_partial_update_is_accepted(self, alice_client):
        response = await alice_client.patch("/users/me", json={"username": "renamed"})

        assert response.status_code == 200
        assert response.json()["email"] == "alice@example.com"

    async def test_avatar_url_cannot_be_set_directly(self, alice_client):
        """Uploads go through PUT /me/avatar; a free URL would load any server's
        image in every viewer's browser."""
        response = await alice_client.patch(
            "/users/me", json={"avatar_url": "https://tracker.example/x.png"}
        )

        assert response.status_code == 200
        assert response.json()["avatar_url"] is None

    async def test_succeeds_while_an_oauth_login_is_in_progress(
        self, alice_client, client, monkeypatch
    ):
        monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "client-id")
        await client.get("/auth/google")

        response = await alice_client.patch("/users/me", json=update_payload())

        assert response.status_code == 200

    async def test_wrong_current_password_is_rejected(self, alice_client, client):
        response = await alice_client.patch(
            "/users/me", json=update_payload(current_password="NotMyPassw0rd!")
        )

        assert response.status_code == 400
        assert response.json() == {"detail": "Current password is incorrect."}
        assert (await alice_client.get("/users/me")).json()["username"] == "alice"
        login = await client.post(
            "/auth/login", json={"email": "alice@example.com", "password": PASSWORD}
        )
        assert login.status_code == 200

    async def test_new_password_needs_the_current_one(self, alice_client):
        response = await alice_client.patch(
            "/users/me", json={"password": "BrandNewPassw0rd!"}
        )

        assert response.status_code == 400
        assert response.json() == {"detail": "Current password is incorrect."}

    async def test_account_without_password_can_set_one(
        self, alice_client, alice, client, session_maker
    ):
        # Google-only accounts have no password to confirm.
        async with session_maker() as session:
            stored = await session.get(User, alice.id)
            stored.password_hash = None
            await session.commit()

        response = await alice_client.patch(
            "/users/me", json={"password": "BrandNewPassw0rd!"}
        )

        assert response.status_code == 200
        login = await client.post(
            "/auth/login",
            json={"email": "alice@example.com", "password": "BrandNewPassw0rd!"},
        )
        assert login.status_code == 200

    async def test_new_username_keeps_the_session(self, login_as, alice):
        first = await login_as(alice)
        second = await login_as(alice)

        response = await first.patch("/users/me", json={"username": "renamed"})

        assert response.status_code == 200
        assert (await first.get("/users/me")).json()["username"] == "renamed"
        assert (await second.get("/users/me")).status_code == 200

    async def test_resending_the_same_email_keeps_the_session(
        self, alice_client, alice
    ):
        response = await alice_client.patch(
            "/users/me", json={"username": "renamed", "email": alice.email}
        )

        assert response.status_code == 200
        assert (await alice_client.get("/users/me")).status_code == 200

    async def test_new_email_keeps_the_session_until_confirmed(
        self, alice_client, mail
    ):
        response = await alice_client.patch(
            "/users/me",
            json={"email": "renamed@example.com", "current_password": PASSWORD},
        )

        assert response.status_code == 200
        assert response.json()["email"] == "alice@example.com"
        assert list(mail.links) == ["renamed@example.com"]
        assert (await alice_client.get("/users/me")).status_code == 200

    async def test_new_email_needs_email_delivery(
        self, alice_client, mail, session_maker, alice
    ):
        mail.is_configured = False

        response = await alice_client.patch(
            "/users/me",
            json={"email": "renamed@example.com", "current_password": PASSWORD},
        )

        assert response.status_code == 503
        assert mail.links == {}
        async with session_maker() as session:
            assert (await session.get(User, alice.id)).email == "alice@example.com"

    @pytest.mark.parametrize("current", [None, "WrongPassword1!"])
    async def test_new_email_needs_the_current_password(
        self, alice_client, session_maker, alice, current
    ):
        """Otherwise a stolen session could move the account to another inbox
        and reset the password from there."""
        response = await alice_client.patch(
            "/users/me",
            json={"email": "thief@example.com", "current_password": current},
        )

        assert response.status_code == 400
        assert response.json() == {"detail": "Current password is incorrect."}
        async with session_maker() as session:
            assert (await session.get(User, alice.id)).email == "alice@example.com"

    async def test_google_only_accounts_change_email_without_one(
        self, make_user, make_client, redis, mail
    ):
        user = await make_user(
            password_hash=None, oauth_provider=OAuthProvider.GOOGLE, oauth_id="g-1"
        )
        google_client = make_client()  # no password to log in with: a session
        session_id = await RedisSessionStore(redis).create_session(user.id)
        google_client.cookies.set("session_id", session_id)
        google_client.cookies.set("csrf_token", "t")
        google_client.headers["X-CSRF-Token"] = "t"

        response = await google_client.patch(
            "/users/me", json={"email": "moved@example.com"}
        )

        assert response.status_code == 200
        assert "moved@example.com" in mail.links

    async def test_a_new_password_closes_the_chat_sockets(self, alice_client, alice):
        """The sockets checked the session only when they connected."""
        socket = ClosableSocket()
        chat_ws.sockets[str(uuid.UUID(bytes=alice.id))] = {socket}
        try:
            response = await alice_client.patch(
                "/users/me",
                json={"password": "BrandNewPassw0rd!", "current_password": PASSWORD},
            )
        finally:
            chat_ws.sockets.clear()

        assert response.status_code == 200
        assert socket.closed


class TestGetUserById:
    async def test_returns_own_profile(self, alice_client, alice):
        response = await alice_client.get(f"/users/{user_uuid(alice)}")

        assert response.status_code == 200
        assert response.json()["id"] == user_uuid(alice)

    async def test_other_users_profile_is_forbidden(self, alice_client, bob):
        response = await alice_client.get(f"/users/{user_uuid(bob)}")

        assert response.status_code == 403
        assert response.json() == {
            "detail": "You do not have permission to access this user's information."
        }

    async def test_invalid_uuid_is_rejected(self, alice_client):
        response = await alice_client.get("/users/not-a-uuid")

        assert response.status_code == 422
        assert response.json() == {"detail": "User ID is invalid."}

    async def test_requires_authentication(self, client, alice):
        response = await client.get(f"/users/{user_uuid(alice)}")

        assert response.status_code == 401


class TestGetUserStats:
    async def test_returns_own_stats(self, alice_client, alice, session_maker):
        async with session_maker() as session:
            session.add(
                UserStats(
                    user_id=alice.id,
                    matches_played=10,
                    wins=6,
                    losses=3,
                    draws=1,
                    rating_elo=1350,
                    highest_scoring_word="QUIZZIFY",
                    highest_word_score=100,
                    total_damage_dealt=5000,
                )
            )
            await session.commit()

        response = await alice_client.get(f"/users/{user_uuid(alice)}/stats")

        assert response.status_code == 200
        assert response.json() == {
            "user_id": user_uuid(alice),
            "matches_played": 10,
            "wins": 6,
            "losses": 3,
            "draws": 1,
            "rating_elo": 1350,
            "highest_scoring_word": "QUIZZIFY",
            "highest_word_score": 100,
            "total_damage_dealt": 5000,
            "win_streak": 0,
            "best_win_streak": 0,
            "highest_heal": 0,
        }

    async def test_user_without_stats_is_not_found(self, alice_client, alice):
        response = await alice_client.get(f"/users/{user_uuid(alice)}/stats")

        assert response.status_code == 404
        assert response.json() == {"detail": "User statistics not found"}

    async def test_other_users_stats_are_forbidden(self, alice_client, bob):
        response = await alice_client.get(f"/users/{user_uuid(bob)}/stats")

        assert response.status_code == 403

    async def test_invalid_uuid_is_rejected(self, alice_client):
        response = await alice_client.get("/users/not-a-uuid/stats")

        assert response.status_code == 422

    async def test_requires_authentication(self, client, alice):
        response = await client.get(f"/users/{user_uuid(alice)}/stats")

        assert response.status_code == 401


class TestGetUserMatches:
    # 0xff can never appear in UTF-8, so these are deterministic stand-ins for the
    # non-text bytes that almost every real uuid4 contains.
    MATCH_ID = uuid.UUID("ffffffff-0000-4000-8000-000000000001")

    async def add_match(self, session_maker, player1, player2):
        async with session_maker() as session:
            session.add(
                Match(
                    id=self.MATCH_ID.bytes,
                    player1_id=player1.id,
                    player2_id=player2.id,
                    time_control_seconds=300,
                    status=MatchStatus.FINISHED,
                )
            )
            await session.commit()

    async def test_user_without_matches_gets_empty_list(self, alice_client, alice):
        response = await alice_client.get(f"/users/{user_uuid(alice)}/matches")

        assert response.status_code == 200
        assert response.json()["items"] == []
        assert response.json()["total"] == 0

    async def test_other_users_matches_are_forbidden(self, alice_client, bob):
        response = await alice_client.get(f"/users/{user_uuid(bob)}/matches")

        assert response.status_code == 403

    async def test_excludes_matches_of_other_players(
        self, alice_client, alice, bob, carol, session_maker
    ):
        await self.add_match(session_maker, bob, carol)

        response = await alice_client.get(f"/users/{user_uuid(alice)}/matches")

        assert response.json()["items"] == []

    async def test_matches_show_both_usernames(
        self, alice_client, alice, bob, session_maker
    ):
        await self.add_match(session_maker, bob, alice)

        item = (await alice_client.get(f"/users/{user_uuid(alice)}/matches")).json()[
            "items"
        ][0]

        assert (item["player1_username"], item["player2_username"]) == ("bob", "alice")

    async def test_a_waiting_lobby_has_no_second_username(
        self, alice_client, alice, session_maker
    ):
        async with session_maker() as session:
            session.add(
                Match(
                    id=self.MATCH_ID.bytes,
                    player1_id=alice.id,
                    time_control_seconds=300,
                    status=MatchStatus.WAITING,
                )
            )
            await session.commit()

        item = (await alice_client.get(f"/users/{user_uuid(alice)}/matches")).json()[
            "items"
        ][0]

        assert (item["player1_username"], item["player2_username"]) == ("alice", None)

    async def test_status_filter_keeps_pages_full(
        self, alice_client, alice, bob, session_maker
    ):
        async with session_maker() as session:
            for n, match_status in enumerate(
                [MatchStatus.FINISHED, MatchStatus.ABANDONED, MatchStatus.FINISHED]
            ):
                session.add(
                    Match(
                        id=uuid.UUID(int=n + 1).bytes,
                        player1_id=alice.id,
                        player2_id=bob.id,
                        time_control_seconds=300,
                        status=match_status,
                    )
                )
            await session.commit()

        everything = (
            await alice_client.get(f"/users/{user_uuid(alice)}/matches")
        ).json()
        finished = (
            await alice_client.get(
                f"/users/{user_uuid(alice)}/matches?status=FINISHED&size=2"
            )
        ).json()

        assert everything["total"] == 3
        assert finished["total"] == 2
        assert [i["status"] for i in finished["items"]] == ["FINISHED", "FINISHED"]

    async def test_same_second_matches_page_without_repeats(
        self, alice_client, alice, bob, session_maker
    ):
        # created_at has one-second precision; ties must not shuffle between pages
        same_second = datetime(2026, 11, 30, 10, 0, 0)
        ids = [uuid.UUID(int=n) for n in range(1, 8)]
        async with session_maker() as session:
            for match_id in ids:
                session.add(
                    Match(
                        id=match_id.bytes,
                        player1_id=alice.id,
                        player2_id=bob.id,
                        time_control_seconds=300,
                        status=MatchStatus.FINISHED,
                        created_at=same_second,
                    )
                )
            await session.commit()

        seen = []
        for page in (1, 2, 3):
            body = (
                await alice_client.get(
                    f"/users/{user_uuid(alice)}/matches?page={page}&size=3"
                )
            ).json()
            seen += [item["id"] for item in body["items"]]

        assert seen == [str(i) for i in reversed(ids)]

    async def test_unknown_status_is_rejected(self, alice_client, alice):
        response = await alice_client.get(
            f"/users/{user_uuid(alice)}/matches?status=DONE"
        )

        assert response.status_code == 422

    async def test_invalid_uuid_is_rejected(self, alice_client):
        response = await alice_client.get("/users/not-a-uuid/matches")

        assert response.status_code == 422

    async def test_requires_authentication(self, client, alice):
        response = await client.get(f"/users/{user_uuid(alice)}/matches")

        assert response.status_code == 401

    async def test_returns_matches_with_uuid_ids(
        self, alice_client, alice, bob, session_maker
    ):
        await self.add_match(session_maker, alice, bob)

        response = await alice_client.get(f"/users/{user_uuid(alice)}/matches")

        assert response.status_code == 200
        match = response.json()["items"][0]
        assert match["id"] == str(self.MATCH_ID)
        assert match["player1_id"] == user_uuid(alice)
        assert match["player2_id"] == user_uuid(bob)
        assert match["status"] == "FINISHED"


class TestUsernameRule:
    @pytest.mark.parametrize(
        "name", ["has space", "emoji\U0001f600", "dot.name", "a/b"]
    )
    async def test_rejects_other_characters(self, alice_client, name):
        response = await alice_client.patch("/users/me", json={"username": name})

        assert response.status_code == 422

    @pytest.mark.parametrize("name", ["new_name", "new-name", "Name42"])
    async def test_accepts_letters_digits_dash_and_underscore(self, alice_client, name):
        response = await alice_client.patch("/users/me", json={"username": name})

        assert response.status_code == 200
        assert response.json()["username"] == name

    async def test_applies_on_register(self, client):
        response = await client.post(
            "/auth/register",
            json={
                "username": "two words",
                "email": "x@example.com",
                "password": PASSWORD,
            },
        )

        assert response.status_code == 422


class TestConfirmEmail:
    async def change(self, alice_client, mail, email="renamed@example.com") -> str:
        await alice_client.patch(
            "/users/me", json={"email": email, "current_password": PASSWORD}
        )
        return mail.links[email]

    async def confirm(self, client, token):
        return await client.post("/users/email/confirm", json={"token": token})

    async def test_sets_the_email_and_signs_out(
        self, alice_client, client, mail, session_maker, alice
    ):
        token = await self.change(alice_client, mail)

        response = await self.confirm(client, token)

        assert response.status_code == 200
        async with session_maker() as session:
            assert (await session.get(User, alice.id)).email == "renamed@example.com"
        assert (await alice_client.get("/users/me")).status_code == 401
        login = await client.post(
            "/auth/login", json={"email": "renamed@example.com", "password": PASSWORD}
        )
        assert login.status_code == 200

    async def test_a_link_works_once(self, alice_client, client, mail):
        token = await self.change(alice_client, mail)
        await self.confirm(client, token)

        response = await self.confirm(client, token)

        assert response.status_code == 400

    async def test_a_newer_request_replaces_the_old_link(
        self, alice_client, client, mail, session_maker, alice
    ):
        first = await self.change(alice_client, mail, "first@example.com")
        await self.change(alice_client, mail, "second@example.com")

        assert (await self.confirm(client, first)).status_code == 400
        async with session_maker() as session:
            assert (await session.get(User, alice.id)).email == "alice@example.com"

    async def test_unknown_token(self, client):
        response = await self.confirm(client, "not-a-token")

        assert response.status_code == 400
        assert response.json() == {
            "detail": "This link is invalid or has expired. Change your email again."
        }

    async def test_email_taken_while_the_link_waited(
        self, alice_client, client, mail, make_user, session_maker, alice
    ):
        token = await self.change(alice_client, mail)
        await make_user(email="renamed@example.com")

        response = await self.confirm(client, token)

        assert response.status_code == 409
        async with session_maker() as session:
            assert (await session.get(User, alice.id)).email == "alice@example.com"

    async def test_a_failed_send_drops_the_link(self, alice_client, client, mail):
        mail.fail = True
        await alice_client.patch(
            "/users/me",
            json={"email": "renamed@example.com", "current_password": PASSWORD},
        )
        mail.fail = False
        token = await self.change(alice_client, mail, "other@example.com")

        assert (await self.confirm(client, token)).status_code == 200
