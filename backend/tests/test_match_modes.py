"""Match modes: RANKED (perks, Elo), CASUAL (perks, no Elo) and CASUAL_NO_PERKS
(no perks, no Elo, the early version's damage-only deck). Each mode has its own
queue; private matches are casual only."""

import json
import uuid

import pytest

pytest.importorskip("lupa", reason="fakeredis needs lupa to run Lua scripts")
models = pytest.importorskip("backend.models")
if not hasattr(models, "MatchMode"):
    pytest.skip("Match modes are not merged yet", allow_module_level=True)

from sqlalchemy import select
from test_match_ws import (  # noqa: F401  (fixtures used by name)
    achievements,
    active_match,
    client,
    connect,
    fake_app,
    finished_game,
    fresh_state,
    until_started,
)

from backend.core.matchmakerworker import MatchmakerWorker
from backend.core.matchmaking_store import MatchmakingQueueStore
from backend.game.balance import NO_PERKS_LETTERS
from backend.game.models import Glyph
from backend.game.rules import (
    apply_perk,
    cast_word,
    reroll_perks,
    select_perks,
    start_turn,
)
from backend.game.setup import build_deck, new_match
from backend.models import Match, MatchMode, MatchStatus, User, UserStats
from backend.ws import match_ws, records


def uid(user) -> str:  # type: ignore[no-untyped-def]
    return str(uuid.UUID(bytes=user.id))


async def join(client, mode: str | None = None, time_control: int = 180):  # type: ignore[no-untyped-def]
    body: dict = {"time_control_seconds": time_control}
    if mode is not None:
        body["mode"] = mode
    return await client.post("/matchmaking/queue", json=body)


async def all_matches(session_maker) -> list[Match]:  # type: ignore[no-untyped-def]
    async with session_maker() as db:
        return list((await db.scalars(select(Match))).all())


@pytest.fixture
def worker(redis, session_maker) -> MatchmakerWorker:  # type: ignore[no-untyped-def]
    return MatchmakerWorker(
        queue_store=MatchmakingQueueStore(redis), session_factory=session_maker
    )


class TestQueues:
    async def test_ranked_is_the_default(self, alice_client) -> None:
        assert (await join(alice_client)).json()["mode"] == "RANKED"

    @pytest.mark.parametrize("mode", ["RANKED", "CASUAL", "CASUAL_NO_PERKS"])
    async def test_each_mode_has_its_own_queue(
        self, alice_client, alice, redis, mode
    ) -> None:
        ticket = (await join(alice_client, mode)).json()

        assert ticket["mode"] == mode
        assert await redis.lrange(f"matchmaking:queue:{mode}:180", 0, -1) == [
            uid(alice)
        ]
        status = (await alice_client.get("/matchmaking/status")).json()
        assert status["mode"] == mode

    async def test_an_unknown_mode_is_refused(self, alice_client) -> None:
        assert (await join(alice_client, "BLITZ")).status_code == 422

    async def test_switching_mode_moves_the_ticket(
        self, alice_client, alice, redis
    ) -> None:
        await join(alice_client, "RANKED")

        ticket = (await join(alice_client, "CASUAL")).json()

        assert ticket["mode"] == "CASUAL"
        assert await redis.lrange("matchmaking:queue:RANKED:180", 0, -1) == []
        assert await redis.lrange("matchmaking:queue:CASUAL:180", 0, -1) == [uid(alice)]

    async def test_leaving_a_casual_queue(self, alice_client, redis) -> None:
        await join(alice_client, "CASUAL_NO_PERKS")

        response = await alice_client.request(
            "DELETE", "/matchmaking/queue", json={"time_control_seconds": 180}
        )

        assert response.status_code == 200
        assert await redis.llen("matchmaking:queue:CASUAL_NO_PERKS:180") == 0

    async def test_a_ticket_from_before_modes_is_replaced(
        self, alice_client, alice, redis
    ) -> None:
        old = {
            "ticket_id": "old",
            "user_id": uid(alice),
            "time_control_seconds": 180,
            "elo": 1200,
            "status": "QUEUED",
            "queued_at": "2026-12-01T00:00:00+00:00",
            "matched_match_id": None,
        }
        await redis.set(f"matchmaking:user:{uid(alice)}", json.dumps(old))
        await redis.rpush("matchmaking:queue:180", uid(alice))

        ticket = (await join(alice_client)).json()

        assert ticket["ticket_id"] != "old"
        assert await redis.llen("matchmaking:queue:180") == 0
        assert await redis.lrange("matchmaking:queue:RANKED:180", 0, -1) == [uid(alice)]


class TestPairing:
    async def test_players_only_meet_their_own_mode(
        self, alice_client, bob_client, carol_client, carol, bob, worker, session_maker
    ) -> None:
        await join(alice_client, "RANKED")
        await join(bob_client, "CASUAL_NO_PERKS")
        await join(carol_client, "CASUAL_NO_PERKS")

        for mode in ("RANKED", "CASUAL", "CASUAL_NO_PERKS"):
            await worker.process_queue_for_time_control(180, mode)

        [match] = await all_matches(session_maker)
        assert {match.player1_id, match.player2_id} == {bob.id, carol.id}
        assert match.mode == MatchMode.CASUAL_NO_PERKS
        status = (await alice_client.get("/matchmaking/status")).json()
        assert status["status"] == "QUEUED"

    async def test_casual_pairs_any_ratings(
        self, make_user, login_as, worker, session_maker
    ) -> None:
        for elo in (900, 1600):
            await join(await login_as(await make_user(elo=elo)), "CASUAL")

        await worker.process_queue_for_time_control(180, "CASUAL")

        [match] = await all_matches(session_maker)
        assert match.mode == MatchMode.CASUAL

    async def test_ranked_still_needs_close_ratings(
        self, make_user, login_as, worker, session_maker
    ) -> None:
        for elo in (900, 1600):
            await join(await login_as(await make_user(elo=elo)), "RANKED")

        await worker.process_queue_for_time_control(180, "RANKED")

        assert await all_matches(session_maker) == []

    async def test_the_match_and_history_show_the_mode(
        self, alice_client, bob_client, alice, worker
    ) -> None:
        await join(alice_client, "CASUAL")
        await join(bob_client, "CASUAL")
        await worker.process_queue_for_time_control(180, "CASUAL")
        match_id = (await alice_client.get("/matchmaking/status")).json()[
            "matched_match_id"
        ]

        detail = (await alice_client.get(f"/matchmaking/matches/{match_id}")).json()
        history = (await alice_client.get(f"/users/{uid(alice)}/matches")).json()

        assert detail["mode"] == "CASUAL"
        assert history["items"][0]["mode"] == "CASUAL"


class TestPrivateMatches:
    async def test_casual_by_default(self, alice_client) -> None:
        response = await alice_client.post("/matchmaking/matches/custom", json={})

        assert (response.status_code, response.json()["mode"]) == (201, "CASUAL")

    async def test_without_perks(self, alice_client, bob_client) -> None:
        lobby = (
            await alice_client.post(
                "/matchmaking/matches/custom", json={"mode": "CASUAL_NO_PERKS"}
            )
        ).json()

        joined = await bob_client.post(
            "/matchmaking/matches/join", json={"invite_code": lobby["invite_code"]}
        )

        assert lobby["mode"] == "CASUAL_NO_PERKS"
        assert joined.json()["mode"] == "CASUAL_NO_PERKS"

    async def test_never_ranked(self, alice_client) -> None:
        response = await alice_client.post(
            "/matchmaking/matches/custom", json={"mode": "RANKED"}
        )

        assert response.status_code == 422


class TestGameWithoutPerks:
    def game(self):  # type: ignore[no-untyped-def]
        g = new_match(seed=1, loadouts=(["sharpen"], []), perks=False)
        g.names = ("alice", "bob")
        g.active_player_index = 0
        start_turn(g)
        return g

    def test_the_deck_is_damage_only(self) -> None:
        deck = build_deck(perks=False)

        assert len(deck) == 40
        assert {(g.type, g.effect_type) for g in deck} == {("power", "damage")}
        assert sorted((g.letter, g.effect_value) for g in deck) == sorted(
            (letter, damage)
            for letter, (damage, copies) in NO_PERKS_LETTERS.items()
            for _ in range(copies)
        )

    def test_no_loadout_and_no_rerolls(self) -> None:
        g = self.game()

        assert (g.perks, g.players[0].perks, g.players[0].rerolls_left) == (
            False,
            [],
            0,
        )

    def test_casting_offers_no_draft(self) -> None:
        g = self.game()
        g.players[0].hand = [Glyph("C", 12), Glyph("A", 6), Glyph("T", 8)]

        cast_word(g, 0, [0, 1, 2], {"CAT"})

        assert g.players[0].draft == []
        assert g.players[1].hp == 100 - 26
        assert g.active_player_index == 1

    @pytest.mark.parametrize(
        "action",
        [
            lambda g: reroll_perks(g, 0),
            lambda g: select_perks(g, 0, []),
            lambda g: apply_perk(g, 0, 1, 0),
        ],
    )
    def test_perk_actions_are_refused(self, action) -> None:  # type: ignore[no-untyped-def]
        with pytest.raises(ValueError, match="This match is played without perks."):
            action(self.game())

    def test_with_perks_a_cast_still_offers_a_draft(self) -> None:
        g = new_match(seed=1)
        g.names = ("alice", "bob")
        g.active_player_index = 0
        start_turn(g)
        g.players[0].hand = [Glyph("C", 12), Glyph("A", 6), Glyph("T", 8)]

        cast_word(g, 0, [0, 1, 2], {"CAT"})

        assert len(g.players[0].draft) == 3


class TestOverTheSocket:
    def test_state_says_there_are_no_perks(self, client, monkeypatch) -> None:  # type: ignore[no-untyped-def]
        async def setup(match_id):  # type: ignore[no-untyped-def]
            return 300, ("a", "b"), None  # no perks

        monkeypatch.setattr(match_ws, "match_setup", setup)
        match_id = str(uuid.uuid4())
        with connect(client, match_id, "a") as a, connect(client, match_id, "b") as b:
            started = until_started(a)
            b.receive_json()
            a.send_json({"type": "REROLL_PERKS"})
            rejected = a.receive_json()

        assert started["perks"] is False
        assert started["you"]["perks"] == []
        assert rejected == {
            "type": "ACTION_REJECTED",
            "reason": "This match is played without perks.",
        }


async def set_mode(session_maker, match_id: str, mode: MatchMode) -> None:  # type: ignore[no-untyped-def]
    async with session_maker() as db:
        match = await db.get(Match, uuid.UUID(match_id).bytes)
        match.mode = mode
        await db.commit()


class TestSetup:
    async def test_no_loadout_without_perks(self, session_maker, alice, bob) -> None:
        match_id = await active_match(session_maker, alice, bob)
        await set_mode(session_maker, match_id, MatchMode.CASUAL_NO_PERKS)

        assert (await records.match_setup(match_id))[2] is None

    async def test_casual_keeps_the_loadout(self, session_maker, alice, bob) -> None:
        match_id = await active_match(session_maker, alice, bob)
        await set_mode(session_maker, match_id, MatchMode.CASUAL)

        assert (await records.match_setup(match_id))[2] == ([], [])


class TestResults:
    async def test_casual_moves_no_elo_but_counts_the_rest(
        self, session_maker, redis, alice, bob, alice_client
    ) -> None:
        match_id = await active_match(session_maker, alice, bob)
        await set_mode(session_maker, match_id, MatchMode.CASUAL)

        await records.save_result(fake_app(redis), match_id, finished_game())

        async with session_maker() as db:
            winner = await db.get(UserStats, alice.id)
            loser = await db.get(UserStats, bob.id)
            match = await db.get(Match, uuid.UUID(match_id).bytes)
            alice_row = await db.get(User, alice.id)
        assert (winner.rating_elo, loser.rating_elo) == (1200, 1200)
        assert (match.player1_elo_before, match.player1_elo_after) == (None, None)
        assert (winner.wins, loser.losses, winner.total_damage_dealt) == (1, 1, 60)
        assert alice_row.xp > 0
        assert match.status == MatchStatus.FINISHED
        result = (
            await alice_client.get(f"/matchmaking/matches/{match_id}/result")
        ).json()
        assert result["mode"] == "CASUAL"
        assert (result["you"]["elo_before"], result["you"]["elo_after"]) == (
            None,
            None,
        )

    async def test_ranked_still_moves_elo(
        self, session_maker, redis, alice, bob
    ) -> None:
        match_id = await active_match(session_maker, alice, bob)

        await records.save_result(fake_app(redis), match_id, finished_game())

        async with session_maker() as db:
            winner = await db.get(UserStats, alice.id)
        assert winner.rating_elo > 1200
