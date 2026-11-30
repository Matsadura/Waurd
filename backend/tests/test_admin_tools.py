"""Game master tools: suspensions, support actions, the audit log, the dashboard,
user filters, stuck matches and chat moderation."""

import time
import uuid
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

pytest.importorskip(
    "backend.core.suspension", reason="Admin tools are not merged into this branch"
)

from conftest import PASSWORD
from sqlalchemy import select

from backend.core.config import settings
from backend.core.email import get_email_sender
from backend.game.setup import new_match
from backend.main import app
from backend.models import (
    AdminAction,
    ChannelType,
    ChatMessage,
    Match,
    MatchStatus,
    OAuthProvider,
    User,
    UserRole,
)
from backend.ws import chat_ws, match_ws, records

GM_ONLY = "Game master role required"


def uid(user: User) -> str:
    return str(uuid.UUID(bytes=user.id))


@pytest.fixture
async def gm(make_user) -> User:
    return await make_user(
        username="gamemaster", email="gm@example.com", role=UserRole.GAME_MASTER
    )


@pytest.fixture
async def gm_client(login_as, gm):
    return await login_as(gm)


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch, session_maker):
    match_ws.matches.clear()
    match_ws.sockets.clear()
    match_ws.ending.clear()
    chat_ws.sockets.clear()
    monkeypatch.setattr(records, "async_session_maker", session_maker)
    yield
    match_ws.matches.clear()
    match_ws.sockets.clear()
    chat_ws.sockets.clear()


class Socket:
    """Stands in for an open WebSocket: records what it was sent."""

    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.closed = False
        # its session was just checked, as when it connected
        self.state = SimpleNamespace(checked_at=time.monotonic())

    async def send_json(self, message: dict) -> None:
        self.sent.append(message)

    async def close(self) -> None:
        self.closed = True


async def actions(session_maker) -> list[AdminAction]:
    async with session_maker() as db:
        return list(await db.scalars(select(AdminAction).order_by(AdminAction.id)))


async def login(client, user: User, password: str = PASSWORD):
    return await client.post(
        "/auth/login", json={"email": user.email, "password": password}
    )


async def set_fields(session_maker, user: User, **fields) -> None:
    async with session_maker() as db:
        row = await db.get(User, user.id)
        for name, value in fields.items():
            setattr(row, name, value)
        await db.commit()


class TestAccess:
    ENDPOINTS = (
        ("get", "/admin/stats", None),
        ("get", "/admin/matches", None),
        ("get", "/admin/chat", None),
        ("get", "/admin/audit", None),
        ("post", "/admin/users/{id}/suspension", {"reason": "spam"}),
        ("delete", "/admin/users/{id}/suspension", None),
        ("post", "/admin/users/{id}/sign-out", None),
        ("delete", "/admin/users/{id}/login-lockout", None),
        ("post", "/admin/users/{id}/password-reset", None),
        ("delete", "/admin/users/{id}/two-factor", None),
        ("post", f"/admin/matches/{uuid.uuid4()}/end", None),
        ("delete", "/admin/chat/1", None),
    )

    @pytest.mark.parametrize(("method", "path", "body"), ENDPOINTS)
    async def test_normal_users_are_refused(
        self, alice_client, bob, method, path, body
    ):
        kwargs = {"json": body} if body else {}

        response = await getattr(alice_client, method)(
            path.format(id=uid(bob)), **kwargs
        )

        assert response.status_code == 403
        assert response.json() == {"detail": GM_ONLY}


class TestSuspension:
    async def test_suspends_and_signs_out(self, gm_client, alice_client, alice):
        response = await gm_client.post(
            f"/admin/users/{uid(alice)}/suspension", json={"reason": "spam", "days": 3}
        )

        assert response.status_code == 200
        body = response.json()
        assert body["suspension_reason"] == "spam"
        until = datetime.fromisoformat(body["suspended_until"])
        assert (
            timedelta(days=2, hours=23) < until - datetime.utcnow() <= timedelta(days=3)
        )
        assert (await alice_client.get("/users/me")).status_code == 401

    async def test_login_is_refused_with_the_reason(self, gm_client, client, alice):
        await gm_client.post(
            f"/admin/users/{uid(alice)}/suspension", json={"reason": "spam", "days": 3}
        )

        response = await login(client, alice)

        assert response.status_code == 403
        assert "suspended until" in response.json()["detail"]
        assert response.json()["detail"].endswith("Reason: spam")
        assert "session_id" not in client.cookies

    async def test_a_wrong_password_does_not_reveal_it(self, gm_client, client, alice):
        await gm_client.post(
            f"/admin/users/{uid(alice)}/suspension", json={"reason": "spam"}
        )

        response = await login(client, alice, "wrong-password")

        assert response.status_code == 401

    async def test_without_days_it_lasts_until_lifted(self, gm_client, client, alice):
        response = await gm_client.post(
            f"/admin/users/{uid(alice)}/suspension", json={"reason": "cheating"}
        )

        assert response.json()["suspended_until"].startswith("9999-12-31")
        detail = (await login(client, alice)).json()["detail"]
        assert "until a game master lifts it" in detail

    async def test_an_open_session_is_refused(self, alice_client, alice, session_maker):
        # suspended straight in the database: the session was not revoked
        await set_fields(
            session_maker,
            alice,
            suspended_until=datetime(9999, 12, 31),
            suspension_reason="x",
        )

        assert (await alice_client.get("/users/me")).status_code == 403

    async def test_an_ended_suspension_lets_them_in(self, client, alice, session_maker):
        await set_fields(
            session_maker,
            alice,
            suspended_until=datetime.utcnow() - timedelta(minutes=1),
        )

        assert (await login(client, alice)).status_code == 200

    async def test_lifting(self, gm_client, client, alice):
        await gm_client.post(
            f"/admin/users/{uid(alice)}/suspension", json={"reason": "x"}
        )

        response = await gm_client.delete(f"/admin/users/{uid(alice)}/suspension")

        assert response.json()["suspended_until"] is None
        assert response.json()["suspension_reason"] is None
        assert (await login(client, alice)).status_code == 200

    async def test_the_2fa_step_is_refused_too(
        self, make_client, alice, session_maker, gm_client
    ):
        sent: list[str] = []

        class Sender:
            is_configured = True

            async def send_code(self, recipient, code, purpose):
                sent.append(code)

        app.dependency_overrides[get_email_sender] = lambda: Sender()
        await set_fields(session_maker, alice, two_factor_enabled=True)
        browser = make_client()
        assert (await login(browser, alice)).status_code == 202
        await gm_client.post(
            f"/admin/users/{uid(alice)}/suspension", json={"reason": "x"}
        )

        response = await browser.post("/auth/2fa/verify", json={"code": sent[-1]})

        assert response.status_code == 403

    async def test_cannot_suspend_self(self, gm_client, gm):
        response = await gm_client.post(
            f"/admin/users/{uid(gm)}/suspension", json={"reason": "x"}
        )

        assert response.status_code == 400
        assert response.json() == {"detail": "You cannot suspend yourself"}

    @pytest.mark.parametrize(
        "body",
        [{}, {"reason": ""}, {"reason": "x", "days": 0}, {"reason": "x", "days": 3651}],
    )
    async def test_invalid_requests(self, gm_client, alice, body):
        response = await gm_client.post(
            f"/admin/users/{uid(alice)}/suspension", json=body
        )

        assert response.status_code == 422

    async def test_unknown_user(self, gm_client):
        response = await gm_client.post(
            f"/admin/users/{uuid.uuid4()}/suspension", json={"reason": "x"}
        )

        assert response.status_code == 404


class TestSupport:
    async def test_sign_out_everywhere(self, gm_client, alice_client, alice):
        response = await gm_client.post(f"/admin/users/{uid(alice)}/sign-out")

        assert response.status_code == 204
        assert (await alice_client.get("/users/me")).status_code == 401

    async def test_details_show_the_lockout_and_clearing_it(
        self, gm_client, client, alice
    ):
        for _ in range(settings.LOGIN_MAX_FAILURES):
            await login(client, alice, "wrong-password")
        assert (await login(client, alice)).status_code == 429

        detail = (await gm_client.get(f"/admin/users/{uid(alice)}")).json()
        assert (detail["login_failures"], detail["login_locked"]) == (
            settings.LOGIN_MAX_FAILURES,
            True,
        )

        response = await gm_client.delete(f"/admin/users/{uid(alice)}/login-lockout")

        assert response.status_code == 204
        assert (await login(client, alice)).status_code == 200

    async def test_disable_two_factor(self, gm_client, alice, session_maker):
        await set_fields(session_maker, alice, two_factor_enabled=True)

        response = await gm_client.delete(f"/admin/users/{uid(alice)}/two-factor")

        assert response.status_code == 200
        assert response.json()["two_factor_enabled"] is False

    async def test_password_reset_email(self, gm_client, alice):
        sent: list[tuple[str, str]] = []

        class Sender:
            is_configured = True

            async def send_password_reset_link(self, recipient, link):
                sent.append((recipient, link))

        app.dependency_overrides[get_email_sender] = lambda: Sender()

        response = await gm_client.post(f"/admin/users/{uid(alice)}/password-reset")

        assert response.status_code == 202
        assert sent and sent[0][0] == "alice@example.com"
        again = await gm_client.post(f"/admin/users/{uid(alice)}/password-reset")
        assert again.status_code == 429

    async def test_password_reset_for_google_only_accounts(self, gm_client, make_user):
        google = await make_user(
            username="googler",
            email="g@example.com",
            password_hash=None,
            oauth_provider=OAuthProvider.GOOGLE,
            oauth_id="g-1",
        )

        class Sender:
            is_configured = True

        app.dependency_overrides[get_email_sender] = lambda: Sender()

        response = await gm_client.post(f"/admin/users/{uid(google)}/password-reset")

        assert response.status_code == 400

    async def test_password_reset_without_email_delivery(self, gm_client, alice):
        class Sender:
            is_configured = False

        app.dependency_overrides[get_email_sender] = lambda: Sender()

        response = await gm_client.post(f"/admin/users/{uid(alice)}/password-reset")

        assert response.status_code == 503


class TestAuditLog:
    async def test_actions_are_logged_with_names(
        self, gm_client, gm, alice, session_maker
    ):
        await gm_client.patch(f"/admin/users/{uid(alice)}", json={"username": "alicia"})
        await gm_client.patch(
            f"/admin/users/{uid(alice)}", json={"role": "GAME_MASTER"}
        )
        await gm_client.post(
            f"/admin/users/{uid(alice)}/suspension", json={"reason": "spam", "days": 1}
        )
        await gm_client.delete(f"/admin/users/{uid(alice)}")

        log = await actions(session_maker)

        assert [a.action for a in log] == [
            "UPDATE_USER",
            "SET_ROLE",
            "SUSPEND",
            "DELETE_USER",
        ]
        assert log[0].target_username == "alice" and log[0].details == {
            "username": "alicia"
        }
        assert log[1].details == {"role": "GAME_MASTER"}
        assert log[2].details == {"days": 1, "reason": "spam"}
        assert all(a.admin_username == "gamemaster" for a in log)

    async def test_nothing_changed_writes_nothing(
        self, gm_client, alice, session_maker
    ):
        await gm_client.patch(f"/admin/users/{uid(alice)}", json={"username": "alice"})
        await gm_client.delete(f"/admin/users/{uid(alice)}/two-factor")

        assert await actions(session_maker) == []

    async def test_list_newest_first_and_by_player(self, gm_client, alice, bob):
        await gm_client.post(f"/admin/users/{uid(alice)}/sign-out")
        await gm_client.post(f"/admin/users/{uid(bob)}/sign-out")

        everything = (await gm_client.get("/admin/audit")).json()
        alices = (await gm_client.get(f"/admin/audit?target_id={uid(alice)}")).json()

        assert everything["total"] == 2
        assert [a["target_username"] for a in everything["actions"]] == ["bob", "alice"]
        assert alices["total"] == 1
        assert alices["actions"][0]["target_id"] == uid(alice)

    async def test_the_entry_outlives_the_player(self, gm_client, alice):
        await gm_client.delete(f"/admin/users/{uid(alice)}")

        entry = (await gm_client.get("/admin/audit")).json()["actions"][0]

        assert (entry["action"], entry["target_username"]) == ("DELETE_USER", "alice")


class TestUserFilters:
    @pytest.fixture
    async def people(self, make_user, session_maker, gm):
        googler = await make_user(
            username="zed",
            email="zed@example.com",
            oauth_provider=OAuthProvider.GOOGLE,
            oauth_id="g-2",
        )
        online = await make_user(username="olive", email="olive@example.com")
        await set_fields(session_maker, online, is_online=True)
        banned = await make_user(username="bart", email="bart@example.com")
        await set_fields(session_maker, banned, suspended_until=datetime(9999, 12, 31))
        return googler, online, banned

    async def names(self, client, query: str) -> list[str]:
        body = (await client.get(f"/admin/users?{query}")).json()
        return [u["username"] for u in body["users"]]

    @pytest.mark.parametrize(
        ("query", "expected"),
        [
            ("role=GAME_MASTER", ["gamemaster"]),
            ("provider=GOOGLE", ["zed"]),
            ("online=true", ["olive"]),
            ("suspended=true", ["bart"]),
            ("sort=username", ["bart", "gamemaster", "olive", "zed"]),
        ],
    )
    async def test_filters_and_sort(self, gm_client, people, query, expected):
        assert await self.names(gm_client, query) == expected

    async def test_not_suspended(self, gm_client, people):
        assert "bart" not in await self.names(gm_client, "suspended=false")

    async def test_last_seen_puts_online_first(self, gm_client, people):
        assert (await self.names(gm_client, "sort=last_seen"))[0] == "olive"

    async def test_suspension_fields_in_the_list(self, gm_client, people):
        users = (await gm_client.get("/admin/users?suspended=true")).json()["users"]

        assert users[0]["suspended_until"].startswith("9999-12-31")

    async def test_unknown_sort(self, gm_client):
        assert (await gm_client.get("/admin/users?sort=elo")).status_code == 422


class TestStats:
    async def test_counts(self, gm_client, alice, bob, session_maker):
        await set_fields(session_maker, alice, is_online=True)
        await set_fields(session_maker, bob, suspended_until=datetime(9999, 12, 31))
        async with session_maker() as db:
            db.add_all(
                [
                    Match(
                        id=uuid.uuid4().bytes,
                        player1_id=alice.id,
                        player2_id=bob.id,
                        time_control_seconds=180,
                        status=MatchStatus.ACTIVE,
                    ),
                    Match(
                        id=uuid.uuid4().bytes,
                        player1_id=alice.id,
                        player2_id=bob.id,
                        time_control_seconds=180,
                        status=MatchStatus.FINISHED,
                        ended_at=datetime.utcnow(),
                    ),
                    Match(
                        id=uuid.uuid4().bytes,
                        player1_id=alice.id,
                        player2_id=bob.id,
                        time_control_seconds=180,
                        status=MatchStatus.FINISHED,
                        ended_at=datetime.utcnow() - timedelta(days=2),
                    ),
                ]
            )
            await db.commit()

        body = (await gm_client.get("/admin/stats")).json()

        assert body == {
            "players": 3,
            "online": 1,
            "game_masters": 1,
            "suspended": 1,
            "live_matches": 1,
            "matches_today": 1,
            "new_players_week": 3,
        }


async def add_match(session_maker, alice, bob, status=MatchStatus.ACTIVE) -> str:
    match_id = uuid.uuid4()
    async with session_maker() as db:
        db.add(
            Match(
                id=match_id.bytes,
                player1_id=alice.id,
                player2_id=bob.id,
                time_control_seconds=180,
                status=status,
            )
        )
        await db.commit()
    return str(match_id)


async def status_of(session_maker, match_id: str) -> MatchStatus:
    async with session_maker() as db:
        return (await db.get(Match, uuid.UUID(match_id).bytes)).status


class TestMatches:
    async def test_lists_active_matches_with_players(
        self, gm_client, alice, bob, session_maker
    ):
        match_id = await add_match(session_maker, alice, bob)
        await add_match(session_maker, alice, bob, MatchStatus.FINISHED)
        match_ws.matches[match_id] = new_match(seed=1)

        body = (await gm_client.get("/admin/matches")).json()

        assert body["total"] == 1
        match = body["matches"][0]
        assert (match["id"], match["player1_username"], match["player2_username"]) == (
            match_id,
            "alice",
            "bob",
        )
        assert match["live"] is True

    async def test_filter_by_player_and_status(
        self, gm_client, alice, bob, carol, session_maker
    ):
        await add_match(session_maker, alice, bob, MatchStatus.FINISHED)
        await add_match(session_maker, bob, carol, MatchStatus.FINISHED)

        body = (
            await gm_client.get(f"/admin/matches?status=FINISHED&user_id={uid(carol)}")
        ).json()

        assert body["total"] == 1
        assert body["matches"][0]["player2_username"] == "carol"

    async def test_ending_a_stuck_match(self, gm_client, alice, bob, session_maker):
        match_id = await add_match(session_maker, alice, bob)

        response = await gm_client.post(f"/admin/matches/{match_id}/end")

        assert response.status_code == 204
        assert await status_of(session_maker, match_id) == MatchStatus.ABANDONED
        entry = (await actions(session_maker))[-1]
        assert entry.action == "END_MATCH"
        assert entry.details == {"match_id": match_id, "players": ["alice", "bob"]}

    async def test_ending_a_live_game_tells_its_players(
        self, gm_client, alice, bob, session_maker
    ):
        match_id = await add_match(session_maker, alice, bob)
        match_ws.matches[match_id] = new_match(seed=1)
        socket = Socket()
        match_ws.sockets[match_id] = {0: socket}

        await gm_client.post(f"/admin/matches/{match_id}/end")

        assert match_id not in match_ws.matches
        assert socket.sent == [{"type": "MATCH_ABORTED"}] and socket.closed
        assert await status_of(session_maker, match_id) == MatchStatus.ABANDONED

    async def test_only_active_matches(self, gm_client, alice, bob, session_maker):
        match_id = await add_match(session_maker, alice, bob, MatchStatus.FINISHED)

        response = await gm_client.post(f"/admin/matches/{match_id}/end")

        assert response.status_code == 400
        assert await status_of(session_maker, match_id) == MatchStatus.FINISHED

    async def test_not_while_saving(self, gm_client, alice, bob, session_maker):
        match_id = await add_match(session_maker, alice, bob)
        match_ws.ending.add(match_id)

        response = await gm_client.post(f"/admin/matches/{match_id}/end")

        assert response.status_code == 400

    async def test_unknown_match(self, gm_client):
        response = await gm_client.post(f"/admin/matches/{uuid.uuid4()}/end")

        assert response.status_code == 404


async def add_message(
    session_maker, sender, text, channel=ChannelType.GLOBAL, receiver=None
):
    async with session_maker() as db:
        row = ChatMessage(
            sender_id=sender.id,
            receiver_id=receiver.id if receiver else None,
            channel_type=channel,
            message_content=text,
        )
        db.add(row)
        await db.commit()
        return row.id


class TestChat:
    async def test_lists_newest_first_with_names(
        self, gm_client, alice, bob, session_maker
    ):
        await add_message(session_maker, alice, "hello all")
        await add_message(session_maker, alice, "psst", ChannelType.DIRECT, bob)

        body = (await gm_client.get("/admin/chat")).json()

        assert body["total"] == 2
        first = body["messages"][0]
        assert (
            first["text"],
            first["sender_username"],
            first["receiver_username"],
        ) == (
            "psst",
            "alice",
            "bob",
        )

    @pytest.mark.parametrize(
        ("query", "expected"),
        [("channel=GLOBAL", ["hello all"]), ("q=PSS", ["psst"])],
    )
    async def test_filters(self, gm_client, alice, bob, session_maker, query, expected):
        await add_message(session_maker, alice, "hello all")
        await add_message(session_maker, alice, "psst", ChannelType.DIRECT, bob)

        body = (await gm_client.get(f"/admin/chat?{query}")).json()

        assert [m["text"] for m in body["messages"]] == expected

    async def test_filter_by_player_covers_both_directions(
        self, gm_client, alice, bob, carol, session_maker
    ):
        await add_message(session_maker, alice, "to bob", ChannelType.DIRECT, bob)
        await add_message(session_maker, carol, "unrelated")

        body = (await gm_client.get(f"/admin/chat?user_id={uid(bob)}")).json()

        assert [m["text"] for m in body["messages"]] == ["to bob"]

    async def test_delete_removes_it_and_tells_open_chats(
        self, gm_client, alice, bob, session_maker
    ):
        message_id = await add_message(session_maker, alice, "rude words")
        socket = Socket()
        chat_ws.sockets[uid(bob)] = {socket}

        response = await gm_client.delete(f"/admin/chat/{message_id}")

        assert response.status_code == 204
        async with session_maker() as db:
            assert await db.get(ChatMessage, message_id) is None
        assert socket.sent == [
            {"type": "CHAT_DELETED", "id": message_id, "channel": "GLOBAL"}
        ]
        entry = (await actions(session_maker))[-1]
        assert (entry.action, entry.target_username) == ("DELETE_MESSAGE", "alice")
        assert entry.details["text"] == "rude words"

    async def test_a_direct_message_only_tells_the_two(
        self, gm_client, alice, bob, carol, session_maker
    ):
        message_id = await add_message(
            session_maker, alice, "hey", ChannelType.DIRECT, bob
        )
        sockets = {user: Socket() for user in (alice, bob, carol)}
        for user, socket in sockets.items():
            chat_ws.sockets[uid(user)] = {socket}

        await gm_client.delete(f"/admin/chat/{message_id}")

        assert [len(s.sent) for s in sockets.values()] == [1, 1, 0]

    async def test_unknown_message(self, gm_client):
        assert (await gm_client.delete("/admin/chat/999")).status_code == 404
