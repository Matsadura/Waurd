"""Public player profiles: GET /players/{id} and /players/{id}/matches."""

import uuid
from datetime import datetime

import pytest

from backend.models import (
    Achievement,
    FriendshipStatus,
    Match,
    MatchStatus,
    User,
    UserAchievement,
    UserStats,
)

PRIVATE = {
    "email",
    "role",
    "oauth_provider",
    "two_factor_enabled",
    "password_hash",
    "xp",
}


def uid(user) -> str:  # type: ignore[no-untyped-def]
    return str(uuid.UUID(bytes=user.id))


async def give(session_maker, *rows) -> None:  # type: ignore[no-untyped-def]
    async with session_maker() as db:
        for row in rows:
            db.add(row)
        await db.commit()


async def add_match(session_maker, p1, p2, status, number):  # type: ignore[no-untyped-def]
    await give(
        session_maker,
        Match(
            id=uuid.UUID(int=number).bytes,
            player1_id=p1.id,
            player2_id=p2.id,
            time_control_seconds=300,
            status=status,
            winner_id=p1.id if status == MatchStatus.FINISHED else None,
        ),
    )


class TestPlayerProfile:
    async def test_shows_safe_fields_only(self, alice_client, bob) -> None:
        response = await alice_client.get(f"/players/{uid(bob)}")

        assert response.status_code == 200
        body = response.json()
        assert (body["id"], body["username"]) == (uid(bob), "bob")
        assert not PRIVATE & set(body)
        assert set(body) == {
            "id",
            "username",
            "avatar_url",
            "created_at",
            "level",
            "xp_into_level",
            "xp_for_next_level",
            "is_online",
            "last_seen_at",
            "friendship",
            "stats",
            "achievements",
        }

    async def test_shows_level_progress_from_xp(
        self, alice_client, bob, session_maker
    ) -> None:
        async with session_maker() as db:
            row = await db.get(User, bob.id)
            row.xp, row.level = 250, 2  # 100 to reach level 2, then 150 of 200
            await db.commit()

        body = (await alice_client.get(f"/players/{uid(bob)}")).json()

        assert (body["level"], body["xp_into_level"], body["xp_for_next_level"]) == (
            2,
            150,
            200,
        )

    async def test_shows_stats(self, alice_client, bob, session_maker) -> None:
        await give(
            session_maker,
            UserStats(
                user_id=bob.id,
                rating_elo=1350,
                wins=7,
                losses=2,
                best_win_streak=4,
                highest_scoring_word="QUIZ",
                highest_word_score=40,
            ),
        )

        stats = (await alice_client.get(f"/players/{uid(bob)}")).json()["stats"]

        assert (stats["rating_elo"], stats["wins"], stats["best_win_streak"]) == (
            1350,
            7,
            4,
        )
        assert stats["highest_scoring_word"] == "QUIZ"

    async def test_stats_are_null_when_there_are_none(self, alice_client, bob) -> None:
        assert (await alice_client.get(f"/players/{uid(bob)}")).json()["stats"] is None

    async def test_lists_only_completed_achievements_newest_first(
        self, alice_client, bob, session_maker
    ) -> None:
        await give(
            session_maker,
            *[
                Achievement(
                    id=a, name=a.title(), description="d", icon_url="", xp_reward=50
                )
                for a in ("first-win", "ten-wins", "wordsmith")
            ],
        )
        await give(
            session_maker,
            UserAchievement(
                user_id=bob.id,
                achievement_id="first-win",
                current_progress=1,
                is_completed=True,
                unlocked_at=datetime(2026, 1, 1),
            ),
            UserAchievement(
                user_id=bob.id,
                achievement_id="wordsmith",
                current_progress=1,
                is_completed=True,
                unlocked_at=datetime(2026, 2, 1),
            ),
            UserAchievement(
                user_id=bob.id,
                achievement_id="ten-wins",
                current_progress=3,
                is_completed=False,
                unlocked_at=datetime(2026, 1, 15),
            ),
        )

        achievements = (await alice_client.get(f"/players/{uid(bob)}")).json()[
            "achievements"
        ]

        assert [a["achievement_id"] for a in achievements] == ["wordsmith", "first-win"]
        assert achievements[0]["name"] == "Wordsmith"

    async def test_strangers_do_not_see_online_status(
        self, alice_client, carol, session_maker
    ) -> None:
        async with session_maker() as db:
            (await db.get(User, carol.id)).is_online = True
            await db.commit()

        stranger = (await alice_client.get(f"/players/{uid(carol)}")).json()

        assert (stranger["is_online"], stranger["last_seen_at"]) == (None, None)

    async def test_friends_see_online_status(
        self, alice_client, alice, bob, make_friendship, session_maker
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        async with session_maker() as db:
            (await db.get(User, bob.id)).is_online = True
            await db.commit()

        body = (await alice_client.get(f"/players/{uid(bob)}")).json()

        assert body["is_online"] is True

    async def test_a_pending_request_is_not_friendship(
        self, alice_client, alice, bob, make_friendship, session_maker
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.PENDING)
        async with session_maker() as db:
            (await db.get(User, bob.id)).is_online = True
            await db.commit()

        assert (await alice_client.get(f"/players/{uid(bob)}")).json()[
            "is_online"
        ] is None

    async def test_you_see_your_own_status(self, alice_client, alice) -> None:
        body = (await alice_client.get(f"/players/{uid(alice)}")).json()

        assert body["is_online"] is False

    @pytest.mark.parametrize("blocker", ["viewer", "player"])
    async def test_a_block_either_way_hides_the_profile(
        self, alice_client, alice, bob, make_friendship, blocker
    ) -> None:
        first, second = (alice, bob) if blocker == "viewer" else (bob, alice)
        await make_friendship(first, second, FriendshipStatus.BLOCKED)

        response = await alice_client.get(f"/players/{uid(bob)}")

        assert response.status_code == 404
        assert response.json() == {"detail": "Player not found"}

    async def test_unknown_player_is_not_found(self, alice_client) -> None:
        response = await alice_client.get(f"/players/{uuid.uuid4()}")

        assert response.status_code == 404

    async def test_invalid_id_is_rejected(self, alice_client) -> None:
        assert (await alice_client.get("/players/not-a-uuid")).status_code == 422

    async def test_requires_authentication(self, client, bob) -> None:
        assert (await client.get(f"/players/{uid(bob)}")).status_code == 401


class TestProfileFriendship:
    async def test_strangers(self, alice_client, bob) -> None:
        body = (await alice_client.get(f"/players/{uid(bob)}")).json()

        assert body["friendship"] == {"status": "NONE", "request_id": None}

    async def test_friends(self, alice_client, alice, bob, make_friendship) -> None:
        await make_friendship(bob, alice, FriendshipStatus.ACCEPTED)

        body = (await alice_client.get(f"/players/{uid(bob)}")).json()

        assert body["friendship"] == {"status": "FRIENDS", "request_id": None}

    async def test_a_request_you_sent(
        self, alice_client, alice, bob, make_friendship
    ) -> None:
        request = await make_friendship(alice, bob, FriendshipStatus.PENDING)

        body = (await alice_client.get(f"/players/{uid(bob)}")).json()

        assert body["friendship"] == {
            "status": "REQUEST_SENT",
            "request_id": request.id,
        }

    async def test_a_request_you_received(
        self, alice_client, alice, bob, make_friendship
    ) -> None:
        request = await make_friendship(bob, alice, FriendshipStatus.PENDING)

        body = (await alice_client.get(f"/players/{uid(bob)}")).json()

        assert body["friendship"] == {
            "status": "REQUEST_RECEIVED",
            "request_id": request.id,
        }

    async def test_the_request_id_accepts_the_request(
        self, alice_client, alice, bob, make_friendship
    ) -> None:
        await make_friendship(bob, alice, FriendshipStatus.PENDING)
        request_id = (await alice_client.get(f"/players/{uid(bob)}")).json()[
            "friendship"
        ]["request_id"]

        response = await alice_client.patch(
            f"/friends/requests/{request_id}", json={"action": "ACCEPTED"}
        )

        assert response.status_code == 200
        body = (await alice_client.get(f"/players/{uid(bob)}")).json()
        assert body["friendship"]["status"] == "FRIENDS"

    async def test_your_own_profile_has_none(self, alice_client, alice) -> None:
        body = (await alice_client.get(f"/players/{uid(alice)}")).json()

        assert body["friendship"] is None


class TestPlayerMatches:
    async def test_lists_their_matches_with_usernames(
        self, alice_client, bob, carol, session_maker
    ) -> None:
        await add_match(session_maker, bob, carol, MatchStatus.FINISHED, 1)

        body = (await alice_client.get(f"/players/{uid(bob)}/matches")).json()

        assert body["total"] == 1
        match = body["items"][0]
        assert (match["player1_username"], match["player2_username"]) == (
            "bob",
            "carol",
        )

    async def test_status_filter_and_pages(
        self, alice_client, bob, carol, session_maker
    ) -> None:
        for n, status in enumerate(
            [MatchStatus.FINISHED, MatchStatus.ABANDONED, MatchStatus.FINISHED], start=1
        ):
            await add_match(session_maker, bob, carol, status, n)

        body = (
            await alice_client.get(
                f"/players/{uid(bob)}/matches?status=FINISHED&size=1"
            )
        ).json()

        assert (body["total"], body["pages"], len(body["items"])) == (2, 2, 1)

    async def test_same_second_matches_page_without_repeats(
        self, alice_client, bob, carol, session_maker
    ) -> None:
        async with session_maker() as db:
            for n in range(1, 8):
                db.add(
                    Match(
                        id=uuid.UUID(int=n).bytes,
                        player1_id=bob.id,
                        player2_id=carol.id,
                        time_control_seconds=300,
                        status=MatchStatus.FINISHED,
                        winner_id=bob.id,
                        created_at=datetime(2026, 11, 30, 10, 0, 0),
                    )
                )
            await db.commit()

        seen = []
        for page in (1, 2, 3):
            body = (
                await alice_client.get(
                    f"/players/{uid(bob)}/matches?page={page}&size=3"
                )
            ).json()
            seen += [item["id"] for item in body["items"]]

        assert seen == [str(uuid.UUID(int=n)) for n in range(7, 0, -1)]

    async def test_a_block_hides_the_matches_too(
        self, alice_client, alice, bob, make_friendship
    ) -> None:
        await make_friendship(bob, alice, FriendshipStatus.BLOCKED)

        response = await alice_client.get(f"/players/{uid(bob)}/matches")

        assert response.status_code == 404

    async def test_requires_authentication(self, client, bob) -> None:
        assert (await client.get(f"/players/{uid(bob)}/matches")).status_code == 401


async def search(client, q: str, **params):  # type: ignore[no-untyped-def]
    return await client.get("/players", params={"q": q, **params})


def names(response) -> list[str]:  # type: ignore[no-untyped-def]
    return [item["username"] for item in response.json()["items"]]


class TestPlayerSearch:
    async def test_finds_part_of_a_name_in_any_case(
        self, alice_client, make_user
    ) -> None:
        for name in ("dragonfly", "snapdragon", "knight"):
            await make_user(username=name)

        response = await search(alice_client, "DRAGON")

        assert response.status_code == 200
        assert sorted(names(response)) == ["dragonfly", "snapdragon"]
        assert response.json()["total"] == 2

    async def test_exact_name_first_then_names_that_start_with_it(
        self, alice_client, make_user
    ) -> None:
        for name in ("aquila", "quill", "quillon", "Quil"):
            await make_user(username=name)

        response = await search(alice_client, "quil")

        assert names(response) == ["Quil", "quill", "quillon", "aquila"]

    async def test_shows_only_public_fields(self, alice_client, make_user) -> None:
        player = await make_user(username="ranked", elo=1450)

        [item] = (await search(alice_client, "ranked")).json()["items"]

        assert item == {
            "id": uid(player),
            "username": "ranked",
            "avatar_url": None,
            "level": player.level,
            "rating_elo": 1450,
        }

    async def test_elo_is_null_without_stats(self, alice_client, make_user) -> None:
        await make_user(username="newcomer")

        [item] = (await search(alice_client, "newcomer")).json()["items"]

        assert item["rating_elo"] is None

    async def test_leaves_you_out(self, alice_client) -> None:
        assert names(await search(alice_client, "alice")) == []

    @pytest.mark.parametrize("blocker", ["viewer", "player"])
    async def test_a_block_either_way_hides_the_player(
        self, alice_client, alice, bob, make_friendship, blocker
    ) -> None:
        first, second = (alice, bob) if blocker == "viewer" else (bob, alice)
        await make_friendship(first, second, FriendshipStatus.BLOCKED)

        assert names(await search(alice_client, "bob")) == []

    @pytest.mark.parametrize("q", ["%", "_", "\\"])
    async def test_wildcards_are_plain_letters(
        self, alice_client, make_user, q
    ) -> None:
        await make_user(username="plain")
        await make_user(username="snake_case")

        expected = ["snake_case"] if q == "_" else []
        assert names(await search(alice_client, q)) == expected

    async def test_pages(self, alice_client, make_user) -> None:
        for number in range(5):
            await make_user(username=f"page{number}")

        response = await search(alice_client, "page", page=2, size=2)

        body = response.json()
        assert names(response) == ["page2", "page3"]
        assert (body["total"], body["page"], body["pages"]) == (5, 2, 3)

    async def test_blank_query_finds_nobody(self, alice_client, bob) -> None:
        response = await search(alice_client, "   ")

        assert response.status_code == 200
        assert response.json()["total"] == 0

    @pytest.mark.parametrize("q", ["", "x" * 33])
    async def test_rejects_empty_or_long_queries(self, alice_client, q) -> None:
        assert (await search(alice_client, q)).status_code == 422

    async def test_requires_authentication(self, client) -> None:
        assert (await search(client, "bob")).status_code == 401
