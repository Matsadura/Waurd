"""GET /matchmaking/matches/{id}/result: what the result screen shows, saved
with the result (XP, level, achievements, clock, perks) or read from the match
and its casts (Elo, the word of the duel, words and damage)."""

import uuid

import pytest

records = pytest.importorskip(
    "backend.ws.records", reason="The match socket is not merged yet"
)
pytest.importorskip(
    "backend.models.match_result", reason="Match results are not merged yet"
)

from test_match_ws import active_match, fake_app, finished_game, game_with_casts

from backend.models import Match, MatchStatus, UserStats


@pytest.fixture(autouse=True)
async def wired(monkeypatch, session_maker):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(records, "async_session_maker", session_maker)
    await records.sync_achievements()


def uid(user) -> str:  # type: ignore[no-untyped-def]
    return str(uuid.UUID(bytes=user.id))


async def finish(session_maker, redis, alice, bob, game=None, stats=True) -> str:  # type: ignore[no-untyped-def]
    match_id = await active_match(session_maker, alice, bob, stats=stats)
    await records.save_result(fake_app(redis), match_id, game or finished_game())
    return match_id


async def result(client, match_id) -> dict:  # type: ignore[no-untyped-def]
    response = await client.get(f"/matchmaking/matches/{match_id}/result")
    assert response.status_code == 200, response.text
    return response.json()


class TestTheWinnersResult:
    async def test_outcome_and_both_sides(
        self, session_maker, redis, alice, bob, alice_client
    ) -> None:
        game = finished_game()
        game.players[0].time_left, game.players[0].perks_used = 92.4, 2
        match_id = await finish(session_maker, redis, alice, bob, game)

        body = await result(alice_client, match_id)

        assert (body["you_won"], body["winner_id"], body["end_reason"]) == (
            True,
            uid(alice),
            "RESIGNATION",
        )
        assert (body["total_turns"], body["time_control_seconds"]) == (5, 180)
        you, them = body["you"], body["opponent"]
        assert you["player"]["username"] == "alice"
        assert them["player"]["username"] == "bob"
        assert (you["elo_before"], you["elo_after"] > 1200) == (1200, True)
        assert (them["elo_before"], them["elo_after"] < 1200) == (1200, True)
        assert (you["words_cast"], you["damage_dealt"]) == (1, 60)
        assert (them["words_cast"], them["damage_dealt"]) == (0, 0)
        assert (you["time_left_seconds"], you["perks_used"]) == (92, 2)
        assert them["final_hp"] == 40

    async def test_xp_and_level_include_achievement_xp(
        self, session_maker, redis, alice, bob, alice_client
    ) -> None:
        match_id = await finish(session_maker, redis, alice, bob)

        progress = (await result(alice_client, match_id))["progress"]

        # 50 for the win, 50 + 100 for first-match and first-win
        assert progress == {
            "xp_gained": 200,
            "xp_before": 0,
            "xp_after": 200,
            "level_before": 1,
            "level_after": 2,
            "xp_into_level": 100,
            "xp_for_next_level": 200,
        }

    async def test_achievements_this_match_moved(
        self, session_maker, redis, alice, bob, alice_client
    ) -> None:
        match_id = await finish(session_maker, redis, alice, bob)

        moved = {
            a["id"]: (a["progress_before"], a["progress_after"], a["completed"])
            for a in (await result(alice_client, match_id))["achievements"]
        }

        assert moved == {
            "first-match": (0, 1, True),
            "first-win": (0, 1, True),
            "ten-wins": (0, 1, False),
            "heavy-hitter": (0, 60, False),
            "wordsmith": (0, 60, False),
        }

    async def test_a_second_match_lists_only_what_moved_again(
        self, session_maker, redis, alice, bob, alice_client
    ) -> None:
        await finish(session_maker, redis, alice, bob)
        match_id = await finish(session_maker, redis, alice, bob, stats=False)

        moved = {
            a["id"]: (a["progress_before"], a["progress_after"])
            for a in (await result(alice_client, match_id))["achievements"]
        }

        # completed ones don't come back; HIT is not a new word for wordsmith
        assert moved == {"ten-wins": (1, 2), "heavy-hitter": (60, 120)}

    async def test_the_word_of_the_duel_is_a_personal_best(
        self, session_maker, redis, alice, bob, alice_client
    ) -> None:
        match_id = await finish(session_maker, redis, alice, bob)

        word = (await result(alice_client, match_id))["word_of_the_duel"]

        assert word == {
            "word": "HIT",
            "score": 60,
            "turn_number": 1,
            "player_id": uid(alice),
            "personal_best": True,
        }


class TestTheLosersResult:
    async def test_their_own_numbers(
        self, session_maker, redis, alice, bob, bob_client
    ) -> None:
        match_id = await finish(session_maker, redis, alice, bob)

        body = await result(bob_client, match_id)

        assert body["you_won"] is False
        assert body["you"]["player"]["username"] == "bob"
        assert body["progress"]["xp_gained"] == 20 + 50  # loss + first-match
        assert [a["id"] for a in body["achievements"]] == ["first-match"]
        # alice's word: not bob's best
        assert body["word_of_the_duel"]["personal_best"] is False


class TestTheWordOfTheDuel:
    async def test_the_highest_score_by_either_player(
        self, session_maker, redis, alice, bob, bob_client
    ) -> None:
        match_id = await finish(session_maker, redis, alice, bob, game_with_casts())

        body = await result(bob_client, match_id)

        # the finishing CAT scores 120 though it removed 74 HP
        assert (
            body["word_of_the_duel"]["word"],
            body["word_of_the_duel"]["score"],
        ) == (
            "CAT",
            120,
        )
        assert body["word_of_the_duel"]["turn_number"] == 3
        assert (body["opponent"]["words_cast"], body["opponent"]["damage_dealt"]) == (
            2,
            26 + 74,
        )
        assert (body["you"]["words_cast"], body["you"]["damage_dealt"]) == (1, 14)

    async def test_no_longer_a_personal_best_once_beaten(
        self, session_maker, redis, alice, bob, alice_client
    ) -> None:
        match_id = await finish(session_maker, redis, alice, bob)
        async with session_maker() as db:
            stats = await db.get(UserStats, alice.id)
            stats.highest_scoring_word, stats.highest_word_score = "QUARTZ", 90
            await db.commit()

        word = (await result(alice_client, match_id))["word_of_the_duel"]

        assert word["personal_best"] is False


class TestWhoCanReadIt:
    async def test_only_its_players(
        self, session_maker, redis, alice, bob, carol_client
    ) -> None:
        match_id = await finish(session_maker, redis, alice, bob)

        response = await carol_client.get(f"/matchmaking/matches/{match_id}/result")

        assert response.status_code == 404

    async def test_not_before_it_ends(
        self, session_maker, alice, bob, alice_client
    ) -> None:
        match_id = await active_match(session_maker, alice, bob)

        response = await alice_client.get(f"/matchmaking/matches/{match_id}/result")

        assert response.status_code == 400

    async def test_bad_and_unknown_ids(self, alice_client) -> None:
        assert (
            await alice_client.get("/matchmaking/matches/nope/result")
        ).status_code == 400
        assert (
            await alice_client.get(f"/matchmaking/matches/{uuid.uuid4()}/result")
        ).status_code == 404

    async def test_needs_a_session(self, client) -> None:
        response = await client.get(f"/matchmaking/matches/{uuid.uuid4()}/result")
        assert response.status_code == 401


async def test_a_match_saved_before_results_existed(
    session_maker, alice, bob, alice_client
) -> None:
    """Older matches have no match_results rows: what was saved still shows."""
    match_id = uuid.uuid4()
    async with session_maker() as db:
        db.add(
            Match(
                id=match_id.bytes,
                player1_id=alice.id,
                player2_id=bob.id,
                time_control_seconds=180,
                status=MatchStatus.FINISHED,
                winner_id=alice.id,
                total_turns=4,
            )
        )
        await db.commit()

    body = await result(alice_client, match_id)

    assert (body["progress"], body["achievements"], body["word_of_the_duel"]) == (
        None,
        [],
        None,
    )
    assert body["you"]["time_left_seconds"] is None
    assert body["you_won"] is True
