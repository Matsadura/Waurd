"""What the play page needs from the backend: players online and the usual
wait, friends in a duel, each duel's best word, and challenges (which are also
how a rematch starts)."""

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from conftest import pair_and_start

pytest.importorskip("lupa", reason="fakeredis needs lupa to run Lua scripts")
notification_models = pytest.importorskip("backend.models.notification")
if not hasattr(notification_models.NotificationKind, "MATCH_CHALLENGE"):
    pytest.skip("Challenges are not merged yet", allow_module_level=True)

from backend.api.v1.endpoints import matchmaking as matchmaking_endpoints
from backend.core.matchmakerworker import MatchmakerWorker
from backend.core.matchmaking_store import MatchmakingQueueStore
from backend.game.models import Match as Game
from backend.models import (
    FriendshipStatus,
    Match,
    MatchCast,
    MatchStatus,
    User,
)
from backend.ws import match_ws


def uid(user) -> str:  # type: ignore[no-untyped-def]
    return str(uuid.UUID(bytes=user.id))


async def add_match(session_maker, p1, p2, status=MatchStatus.FINISHED, **kw):  # type: ignore[no-untyped-def]
    async with session_maker() as db:
        match = Match(
            id=uuid.uuid4().bytes,
            player1_id=p1.id,
            player2_id=p2.id,
            time_control_seconds=180,
            status=status,
            **kw,
        )
        db.add(match)
        await db.commit()
        await db.refresh(match)
    return match


async def set_online(session_maker, *users) -> None:  # type: ignore[no-untyped-def]
    async with session_maker() as db:
        for user in users:
            (await db.get(User, user.id)).is_online = True
        await db.commit()


class TestOverview:
    async def test_players_online_and_no_wait_yet(
        self, alice_client, alice, bob, session_maker
    ) -> None:
        await set_online(session_maker, alice, bob)

        body = (await alice_client.get("/matchmaking/overview")).json()

        assert body == {
            "players_online": 2,
            "typical_wait_seconds": {
                "RANKED": None,
                "CASUAL": None,
                "CASUAL_NO_PERKS": None,
            },
        }

    async def test_the_usual_wait_is_the_median_of_recent_matches(
        self, alice_client, redis
    ) -> None:
        store = MatchmakingQueueStore(redis)
        for seconds in (40, 5, 12):
            await store.record_wait("CASUAL", seconds)

        body = (await alice_client.get("/matchmaking/overview")).json()

        assert body["typical_wait_seconds"]["CASUAL"] == 12
        assert body["typical_wait_seconds"]["RANKED"] is None

    async def test_only_recent_waits_count(self, redis) -> None:
        store = MatchmakingQueueStore(redis)
        for _ in range(30):
            await store.record_wait("RANKED", 100)
        for _ in range(20):
            await store.record_wait("RANKED", 3)

        assert await store.typical_wait("RANKED") == 3

    async def test_a_match_records_both_waits(
        self, alice_client, bob_client, redis, session_maker
    ) -> None:
        for client in (alice_client, bob_client):
            await client.post(
                "/matchmaking/queue",
                json={"time_control_seconds": 180, "mode": "CASUAL"},
            )
        store = MatchmakingQueueStore(redis)
        # both queued 20 seconds ago
        for client_user in await redis.keys("matchmaking:user:*"):
            ticket = await redis.get(client_user)
            earlier = (datetime.now(UTC) - timedelta(seconds=20)).isoformat()
            data = json.loads(ticket)
            data["queued_at"] = earlier
            await redis.set(client_user, json.dumps(data))

        worker = MatchmakerWorker(queue_store=store, session_factory=session_maker)
        await pair_and_start(worker, 180, "CASUAL")

        waits = [int(w) for w in await redis.lrange("matchmaking:waits:CASUAL", 0, -1)]
        assert len(waits) == 2 and all(19 <= w <= 25 for w in waits)

    async def test_needs_a_session(self, client) -> None:
        assert (await client.get("/matchmaking/overview")).status_code == 401


class TestFriendsInADuel:
    async def test_a_friend_in_an_active_match(
        self, alice_client, alice, bob, carol, make_friendship, session_maker
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        await make_friendship(alice, carol, FriendshipStatus.ACCEPTED)
        match = await add_match(session_maker, bob, carol, MatchStatus.ACTIVE)
        live = Game(players=[], turn=9)
        match_ws.matches[str(uuid.UUID(bytes=match.id))] = live
        try:
            items = (await alice_client.get("/friends")).json()["items"]
        finally:
            match_ws.matches.clear()

        by_name = {i["username"]: (i["in_match"], i["match_turn"]) for i in items}
        assert by_name == {"bob": (True, 9), "carol": (True, 9)}

    async def test_a_finished_match_is_not_playing(
        self, alice_client, alice, bob, make_friendship, session_maker
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        await add_match(session_maker, bob, alice)

        [item] = (await alice_client.get("/friends")).json()["items"]

        assert (item["in_match"], item["match_turn"]) == (False, None)

    async def test_a_match_not_running_here_has_no_turn(
        self, alice_client, alice, bob, carol, make_friendship, session_maker
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        await add_match(session_maker, bob, carol, MatchStatus.ACTIVE)

        [item] = (await alice_client.get("/friends")).json()["items"]

        assert (item["in_match"], item["match_turn"]) == (True, None)


class TestBestWordInHistory:
    async def test_each_players_own_best_word(
        self, alice_client, alice, bob, session_maker
    ) -> None:
        match = await add_match(session_maker, alice, bob)
        empty = await add_match(session_maker, alice, bob)

        def cast(player, turn, word, values):  # type: ignore[no-untyped-def]
            glyphs = [
                {
                    "letter": ch,
                    "effect_value": v,
                    "type": "power",
                    "effect_type": "damage",
                    "bonus": None,
                }
                for ch, v in zip(word, values)
            ]
            return MatchCast(
                match_id=match.id,
                turn_number=turn,
                player_id=player.id,
                word_played=word,
                glyphs_payload={"glyphs": glyphs},
            )

        async with session_maker() as db:
            db.add_all(
                [
                    cast(alice, 1, "CAT", [12, 6, 8]),
                    cast(bob, 2, "QUARTZ", [20, 6, 6, 8, 8, 10]),
                    cast(alice, 3, "TO", [8, 6]),
                ]
            )
            await db.commit()

        mine = (await alice_client.get(f"/users/{uid(alice)}/matches")).json()["items"]
        theirs = (await alice_client.get(f"/players/{uid(bob)}/matches")).json()[
            "items"
        ]

        words = {i["id"]: (i["best_word"], i["best_word_score"]) for i in mine}
        assert words[str(uuid.UUID(bytes=match.id))] == ("CAT", 26)
        assert words[str(uuid.UUID(bytes=empty.id))] == (None, None)
        bob_words = {i["id"]: i["best_word"] for i in theirs}
        assert bob_words[str(uuid.UUID(bytes=match.id))] == "QUARTZ"


@pytest.fixture
def pushed(monkeypatch):  # type: ignore[no-untyped-def]
    calls: list[tuple] = []

    async def record(*args):  # type: ignore[no-untyped-def]
        calls.append(args)

    monkeypatch.setattr(matchmaking_endpoints, "notify_challenge", record)
    return calls


async def challenge(client, user, **body):  # type: ignore[no-untyped-def]
    return await client.post(
        "/matchmaking/challenges",
        json={"user_id": uid(user), "time_control_seconds": 180, **body},
    )


async def challenges(client) -> list[dict]:  # type: ignore[no-untyped-def]
    items = (await client.get("/notifications")).json()["items"]
    return [n for n in items if n["kind"] == "MATCH_CHALLENGE"]


class TestChallenges:
    async def test_a_friend_gets_the_lobby_code(
        self, alice_client, bob_client, alice, bob, make_friendship, pushed
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)

        response = await challenge(alice_client, bob, mode="CASUAL_NO_PERKS")

        assert response.status_code == 201
        lobby = response.json()
        assert (lobby["status"], lobby["mode"]) == ("WAITING", "CASUAL_NO_PERKS")
        [note] = await challenges(bob_client)
        assert note["user"]["username"] == "alice"
        assert note["challenge"] == {
            "match_id": lobby["id"],
            "invite_code": lobby["invite_code"],
            "time_control_seconds": 180,
            "mode": "CASUAL_NO_PERKS",
        }
        assert await challenges(alice_client) == []
        [(note_id, sender, recipient, info)] = pushed
        assert (note_id, sender["username"], recipient) == (note["id"], "alice", bob.id)
        assert info["invite_code"] == lobby["invite_code"]

    async def test_a_past_opponent_can_be_challenged(
        self, alice_client, alice, bob, session_maker, pushed
    ) -> None:
        await add_match(session_maker, bob, alice)

        assert (await challenge(alice_client, bob)).status_code == 201

    async def test_not_a_stranger(self, alice_client, bob, pushed) -> None:
        response = await challenge(alice_client, bob)

        assert response.status_code == 403
        assert pushed == []

    async def test_not_a_blocked_player(
        self, alice_client, alice, bob, make_friendship, pushed
    ) -> None:
        await make_friendship(bob, alice, FriendshipStatus.BLOCKED)

        assert (await challenge(alice_client, bob)).status_code == 404

    async def test_not_yourself(self, alice_client, alice, pushed) -> None:
        assert (await challenge(alice_client, alice)).status_code == 404

    async def test_never_ranked(
        self, alice_client, alice, bob, make_friendship, pushed
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)

        assert (await challenge(alice_client, bob, mode="RANKED")).status_code == 422

    async def test_not_while_queued(
        self, alice_client, alice, bob, make_friendship, pushed
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        await alice_client.post(
            "/matchmaking/queue", json={"time_control_seconds": 180}
        )

        assert (await challenge(alice_client, bob)).status_code == 400

    async def test_joining_starts_the_duel_and_clears_the_challenge(
        self, alice_client, bob_client, alice, bob, make_friendship, pushed
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        lobby = (await challenge(alice_client, bob)).json()

        joined = await bob_client.post(
            "/matchmaking/matches/join", json={"invite_code": lobby["invite_code"]}
        )

        assert joined.json()["status"] == "ACTIVE"
        assert await challenges(bob_client) == []
        assert (await bob_client.get("/notifications")).json()["unread"] == 0

    async def test_a_cancelled_challenge_disappears(
        self, alice_client, bob_client, alice, bob, make_friendship, pushed
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        lobby = (await challenge(alice_client, bob)).json()
        assert len(await challenges(bob_client)) == 1

        await alice_client.delete(f"/matchmaking/matches/{lobby['id']}")

        body = (await bob_client.get("/notifications")).json()
        assert (body["items"], body["total"], body["unread"]) == ([], 0, 0)

    async def test_a_friend_request_still_shows_beside_it(
        self,
        alice_client,
        bob_client,
        carol_client,
        alice,
        bob,
        make_friendship,
        pushed,
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        await carol_client.post("/friends/requests", json={"username": "bob"})
        await challenge(alice_client, bob)

        kinds = [
            n["kind"] for n in (await bob_client.get("/notifications")).json()["items"]
        ]

        assert kinds == ["MATCH_CHALLENGE", "FRIEND_REQUEST"]

    async def test_the_play_page_asks_for_challenges_only(
        self,
        alice_client,
        bob_client,
        carol_client,
        alice,
        bob,
        make_friendship,
        pushed,
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        await challenge(alice_client, bob)
        await carol_client.post("/friends/requests", json={"username": "bob"})

        body = (
            await bob_client.get(
                "/notifications?kind=MATCH_CHALLENGE&kind=CHALLENGE_DECLINED"
            )
        ).json()

        assert [n["kind"] for n in body["items"]] == ["MATCH_CHALLENGE"]
        assert (body["total"], body["unread"]) == (1, 2)
        assert (await bob_client.get("/notifications?kind=NOPE")).status_code == 422


@pytest.fixture
def declined_push(monkeypatch):  # type: ignore[no-untyped-def]
    calls: list[tuple] = []

    async def record(*args):  # type: ignore[no-untyped-def]
        calls.append(args)

    monkeypatch.setattr(matchmaking_endpoints, "notify_challenge_declined", record)
    return calls


async def decline(client, lobby_id: str):  # type: ignore[no-untyped-def]
    return await client.post(f"/matchmaking/challenges/{lobby_id}/decline")


class TestDecliningAChallenge:
    async def test_the_lobby_closes_and_the_challenger_is_told(
        self,
        alice_client,
        bob_client,
        alice,
        bob,
        make_friendship,
        session_maker,
        pushed,
        declined_push,
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        lobby = (await challenge(alice_client, bob)).json()

        response = await decline(bob_client, lobby["id"])

        assert response.status_code == 200
        async with session_maker() as db:
            match = await db.get(Match, uuid.UUID(lobby["id"]).bytes)
        assert match.status == MatchStatus.ABANDONED
        assert await challenges(bob_client) == []
        [note] = (await alice_client.get("/notifications")).json()["items"]
        assert (note["kind"], note["user"]["username"], note["is_read"]) == (
            "CHALLENGE_DECLINED",
            "bob",
            False,
        )
        [(note_id, decliner, challenger, match_id)] = declined_push
        assert (note_id, decliner["username"], challenger, match_id) == (
            note["id"],
            "bob",
            alice.id,
            lobby["id"],
        )
        # alice is free again: her lobby page sends her back to Play
        status = await alice_client.get("/matchmaking/status")
        assert status.status_code == 404

    async def test_only_the_challenged_player_can_decline(
        self,
        alice_client,
        carol_client,
        alice,
        bob,
        make_friendship,
        pushed,
        declined_push,
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        lobby = (await challenge(alice_client, bob)).json()

        assert (await decline(carol_client, lobby["id"])).status_code == 404
        assert (await decline(alice_client, lobby["id"])).status_code == 404
        assert declined_push == []

    async def test_not_once_the_duel_started(
        self,
        alice_client,
        bob_client,
        alice,
        bob,
        make_friendship,
        pushed,
        declined_push,
    ) -> None:
        await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
        lobby = (await challenge(alice_client, bob)).json()
        await bob_client.post(
            "/matchmaking/matches/join", json={"invite_code": lobby["invite_code"]}
        )

        assert (await decline(bob_client, lobby["id"])).status_code == 400
        assert declined_push == []

    async def test_bad_and_unknown_ids(self, bob_client) -> None:
        assert (await decline(bob_client, "nope")).status_code == 400
        assert (await decline(bob_client, str(uuid.uuid4()))).status_code == 404


class TestCastsSavedBeforeGlyphEffects:
    """Casts saved before glyph effects (PR #36) store {"letter", "damage"}."""

    async def add_old_cast(self, session_maker, match, player, word, damages):  # type: ignore[no-untyped-def]
        async with session_maker() as db:
            db.add(
                MatchCast(
                    match_id=match.id,
                    turn_number=1,
                    player_id=player.id,
                    word_played=word,
                    glyphs_payload={
                        "glyphs": [
                            {"letter": ch, "damage": d} for ch, d in zip(word, damages)
                        ]
                    },
                )
            )
            await db.commit()

    async def test_history_scores_them(
        self, alice_client, alice, bob, session_maker
    ) -> None:
        match = await add_match(session_maker, alice, bob)
        await self.add_old_cast(session_maker, match, alice, "CAT", [12, 6, 8])

        response = await alice_client.get(f"/users/{uid(alice)}/matches")

        assert response.status_code == 200
        [item] = response.json()["items"]
        assert (item["best_word"], item["best_word_score"]) == ("CAT", 26)

    async def test_the_result_scores_them(
        self, alice_client, alice, bob, session_maker
    ) -> None:
        match = await add_match(session_maker, alice, bob, winner_id=alice.id)
        await self.add_old_cast(session_maker, match, alice, "CAT", [12, 6, 8])

        response = await alice_client.get(
            f"/matchmaking/matches/{uuid.UUID(bytes=match.id)}/result"
        )

        assert response.status_code == 200
        word = response.json()["word_of_the_duel"]
        assert (word["word"], word["score"]) == ("CAT", 26)
