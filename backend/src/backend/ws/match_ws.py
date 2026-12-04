"""Live games over the WebSocket: the games in memory, sockets and timers."""

import asyncio
import logging
import math
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, FastAPI, WebSocket, WebSocketDisconnect

from backend.core.config import settings
from backend.core.session_store import RedisSessionStore
from backend.game.balance import GRACE_SECONDS
from backend.game.models import Glyph, Match
from backend.game.perks.catalog import CATALOG
from backend.game.rules import (
    apply_perk,
    cast_word,
    lose_by_disconnect,
    pass_turn,
    reroll_perks,
    resign,
    select_perks,
    start_turn,
    use_time,
)
from backend.game.setup import load_words, new_match
from backend.ws.records import (
    abandon,
    final_result,
    match_setup,
    save_result,
    seat_in_match,
)

logger = logging.getLogger("uvicorn.error")

router = APIRouter()
DATA_DIR = Path(__file__).parent.parent / "data"
WORDS = load_words(DATA_DIR / "enable1.txt")
matches: dict[str, Match] = {}
sockets: dict[str, dict[int, WebSocket]] = {}
clocks: dict[str, asyncio.Task] = {}

timers: dict[tuple[str, int], asyncio.Task] = {}
timer_deadlines: dict[tuple[str, int], float] = {}
ending: set[str] = set()  # matches being saved, still in `matches` meanwhile
# The word the active player is building, shown face up to the opponent:
# (seat, turn, hand positions in slot order). Letters are read from the hand
# when sent, so a perk that changes a placed glyph shows at once.
drafts: dict[str, tuple[int, int, list[int]]] = {}
DRAFT_MAX_GLYPHS = 8  # the arena's word slots


def start_grace_timer(app: FastAPI, match_id: str, seat: int) -> None:
    cancel_grace_timer(match_id, seat)
    timer_deadlines[(match_id, seat)] = time.monotonic() + GRACE_SECONDS
    timers[(match_id, seat)] = asyncio.create_task(
        end_if_still_gone(app, match_id, seat)
    )


def cancel_grace_timer(match_id: str, seat: int) -> bool:
    timer_deadlines.pop((match_id, seat), None)
    task = timers.pop((match_id, seat), None)
    if task is not None and task is not asyncio.current_task():
        task.cancel()
    return task is not None


def grace_remaining(match_id: str, seat: int) -> int | None:
    deadline = timer_deadlines.get((match_id, seat))
    if deadline is None:
        return None
    return min(GRACE_SECONDS, max(0, math.ceil(deadline - time.monotonic())))


def stop_clock(match_id: str) -> None:
    task = clocks.pop(match_id, None)
    if task is not None and task is not asyncio.current_task():
        task.cancel()


async def user_id_from_cookie(ws: WebSocket) -> str | None:
    """The logged-in user's id, read the same way get_current_user does."""
    session_id = ws.cookies.get(settings.SESSION_COOKIE_NAME)
    if not session_id:
        return None
    store = RedisSessionStore(
        ws.app.state.redis, ttl_seconds=settings.SESSION_TTL_SECONDS
    )
    session = await store.get_session(session_id)
    return session["user_id"] if session else None


async def end_match(app: FastAPI, match_id: str, match: Match) -> None:
    # The match stays in memory until it's saved: until then the row is still
    # ACTIVE, and a player reconnecting must find this match, not start anew.
    if match_id in ending or matches.get(match_id) is not match:
        return  # already ended
    ending.add(match_id)
    stop_clock(match_id)
    cancel_grace_timer(match_id, 0)
    cancel_grace_timer(match_id, 1)
    try:
        await save_result(app, match_id, match)
    except Exception:
        logger.exception("Could not save result of match %s", match_id)
    finally:
        ending.discard(match_id)
        matches.pop(match_id, None)
        drafts.pop(match_id, None)


async def resign_live(app: FastAPI, match_id: str, user_id: str) -> bool:
    """Resign a game being played over the socket. False if there is none."""
    match = matches.get(match_id)
    if match is None or match.winner is not None:
        return False
    me = await seat_in_match(match_id, user_id)
    if me is None:
        return False
    if match.turn == 0:  # never started: no winner and no rating change
        await abort(app, match_id)
        return True
    await apply_clock(app, match_id, match)
    if match.winner is None:  # the clock may have just ended it
        resign(match, me)
        await broadcast(match_id)
        await end_match(app, match_id, match)
    return True


async def end_if_still_gone(app: FastAPI, match_id: str, me: int) -> None:
    """After the grace period: abort a match that never started, else the missing player loses."""
    await asyncio.sleep(GRACE_SECONDS)
    timers.pop((match_id, me), None)
    timer_deadlines.pop((match_id, me), None)
    match = matches.get(match_id)
    if match is None or match.winner is not None:
        return
    if match.turn == 0:
        await abort(app, match_id)
        return
    await apply_clock(app, match_id, match)
    if match.winner is not None:  # the clock ended it first
        return
    lose_by_disconnect(match, me)
    await broadcast(match_id)
    await end_match(app, match_id, match)


async def abort(app: FastAPI, match_id: str) -> None:
    """A match that never started: no winner, no rating change, both players free."""
    drafts.pop(match_id, None)
    if matches.pop(match_id, None) is None:
        return  # already ended
    stop_clock(match_id)
    cancel_grace_timer(match_id, 0)
    cancel_grace_timer(match_id, 1)
    try:
        await abandon(app, match_id)
    except Exception:
        logger.exception("Could not abort match %s", match_id)
    for socket in list(sockets.pop(match_id, {}).values()):
        try:
            await socket.send_json({"type": "MATCH_ABORTED"})
            await socket.close()
        except (WebSocketDisconnect, RuntimeError):
            pass


async def left(ws: WebSocket, match_id: str, me: int) -> None:
    """A socket closed: forget it, and start the forfeit timer if the game is live."""
    seats = sockets.get(match_id, {})
    if seats.get(me) is not ws:
        return  # this seat already has a newer connection, so the player isn't gone
    del seats[me]
    if not seats:
        del sockets[match_id]

    match = matches.get(match_id)
    if match is None or match.winner is not None:
        return
    start_grace_timer(ws.app, match_id, me)
    if match.turn > 0:
        match.log.append(f"{match.names[me]} disconnected")
        await send_to_others(
            match_id,
            me,
            {"type": "OPPONENT_DISCONNECTED", "grace_seconds": GRACE_SECONDS},
        )
        await broadcast(match_id)  # the log line


def glyph_view(glyph: Glyph) -> dict:
    return {
        "letter": glyph.letter,
        "type": glyph.type,
        "effect_type": glyph.effect_type,
        "effect_value": glyph.effect_value,
        "bonus": glyph.bonus,  # a bonus perk's id, or null
    }


def perk_view(perk_id: str) -> dict:
    spec = CATALOG[perk_id]
    return {
        "perk_id": spec.id,
        "name": spec.name,
        "rarity": spec.rarity,
        "description": spec.description,
        "target": spec.target,
        "durability": spec.durability,
    }


def view(match: Match, me: int, match_id: str = "") -> dict:
    """What one player is allowed to see: their own hand, never the opponent's."""
    player = match.players[me]
    opponent = match.players[1 - me]
    return {
        "type": "STATE",
        "turn": match.turn,
        "your_turn": match.active_player_index == me,
        "winner": match.winner,
        "you_won": None if match.winner is None else match.winner == me,
        "end_reason": match.end_reason,
        "perks": match.perks,  # false in casual without perks: hide the perk UI
        "you": {
            "hp": player.hp,
            "hand": [
                {"position": i, **glyph_view(glyph)}
                for i, glyph in enumerate(player.hand)
            ],
            # sorted so the next draws stay secret
            "draw_pile": [
                glyph_view(g) for g in sorted(player.draw_pile, key=lambda g: g.letter)
            ],
            "discard_pile": [glyph_view(g) for g in player.discard_pile],
            "defense": player.defense,
            "statuses": player.statuses,
            # durability_left is null for perks that never break
            "perks": [
                {
                    "instance_id": p.id,
                    **perk_view(p.perk_id),
                    "durability_left": p.durability,
                }
                for p in player.perks
            ],
            # after your cast: pick one (or skip) to end the turn
            "draft": (
                {
                    "options": [perk_view(p) for p in player.draft],
                    "rerolls_left": player.rerolls_left,
                }
                if player.draft
                else None
            ),
        },
        # the opponent's glyphs stay hidden: only how many
        "opponent": {
            "hp": opponent.hp,
            "hand_size": len(opponent.hand),
            "draw_pile_size": len(opponent.draw_pile),
            "discard_pile_size": len(opponent.discard_pile),
            "defense": opponent.defense,
            "statuses": opponent.statuses,
            "perk_count": len(opponent.perks),
            # the word they are building this turn, face up
            "draft": draft_view(match, match_id, 1 - me),
        },
        "time_left": {
            "you": round(player.time_left, 1),
            "opponent": round(opponent.time_left, 1),
        },
        "log": match.log,
    }


def draft_view(match: Match, match_id: str, seat: int) -> list[dict]:
    """The glyphs `seat` has placed so far this turn; empty otherwise."""
    draft = drafts.get(match_id)
    if (
        draft is None
        or draft[0] != seat
        or draft[1] != match.turn
        or match.active_player_index != seat
    ):
        return []
    hand = match.players[seat].hand
    return [glyph_view(hand[p]) for p in draft[2] if p < len(hand)]


async def update_draft(match_id: str, match: Match, me: int, positions) -> None:  # type: ignore[no-untyped-def]
    """Keep the word `me` is building and show it to the opponent. Only
    cosmetic, so anything off (not their turn, a perk to pick, bad positions)
    is dropped quietly instead of rejected."""
    player = match.players[me]
    if (
        match.turn == 0
        or match.winner is not None
        or match.active_player_index != me
        or player.draft  # already cast: picking a perk
        or not isinstance(positions, list)
        or len(positions) > DRAFT_MAX_GLYPHS
        or len(set(positions)) != len(positions)
        or not all(
            isinstance(p, int) and not isinstance(p, bool) and 0 <= p < len(player.hand)
            for p in positions
        )
    ):
        return
    drafts[match_id] = (me, match.turn, positions)
    await send_to_others(
        match_id,
        me,
        {"type": "OPPONENT_DRAFT", "glyphs": draft_view(match, match_id, me)},
    )


async def broadcast(match_id: str) -> None:
    match = matches[match_id]
    for me, socket in list(sockets.get(match_id, {}).items()):
        try:
            await socket.send_json(view(match, me, match_id))
        except (WebSocketDisconnect, RuntimeError):
            pass  # that player's own loop notices the drop and cleans up


async def send_to_others(match_id: str, me: int, message: dict) -> None:
    for seat, socket in list(sockets.get(match_id, {}).items()):
        if seat == me:
            continue
        try:
            await socket.send_json(message)
        except (WebSocketDisconnect, RuntimeError):
            pass  # that player's own loop notices the drop and cleans up


def restart_clock(app: FastAPI, match_id: str, match: Match) -> None:
    """Wake up when the active player's time would run out."""
    stop_clock(match_id)
    if match.turn == 0 or match.winner is not None:
        return
    player = match.players[match.active_player_index]
    clocks[match_id] = asyncio.create_task(flag_fall(app, match_id, player.time_left))


async def flag_fall(app: FastAPI, match_id: str, seconds: float) -> None:
    """The active player's time would be up now: end on timeout if it is."""
    await asyncio.sleep(seconds)
    match = matches.get(match_id)
    if match is None:
        return
    await apply_clock(app, match_id, match)


async def apply_clock(app: FastAPI, match_id: str, match: Match) -> None:
    """Charge the active player's time; if it ran out, end the match on timeout."""
    use_time(match, time.monotonic())
    if match.winner is not None:
        await broadcast(match_id)
        await end_match(app, match_id, match)
        return
    restart_clock(app, match_id, match)


@router.websocket("/matches/{match_id}")
async def play(ws: WebSocket, match_id: str) -> None:
    try:
        match_id = str(uuid.UUID(match_id))  # one spelling per match
    except ValueError:
        await ws.close()
        return

    origin = ws.headers.get("origin")
    if origin not in settings.CORS_ORIGINS:
        logger.info("WS rejected: origin %r is not allowed", origin)
        await ws.close()
        return

    user_id = await user_id_from_cookie(ws)
    if user_id is None:
        logger.info("WS rejected: no valid session cookie")
        await ws.close()
        return

    me = await seat_in_match(match_id, user_id)
    if me is None:
        result = await final_result(match_id, user_id)
        if result is None:
            logger.info(
                "WS rejected: user %s has no seat in match %s", user_id, match_id
            )
            await ws.close()
            return
        await ws.accept()  # the match is over: show its result and say goodbye
        await ws.send_json(result)
        await ws.close()
        return

    seconds, names, loadouts = await match_setup(match_id)
    await ws.accept()
    if match_id not in matches:
        matches[match_id] = new_match(
            seed=None,
            time_control_seconds=seconds,
            loadouts=loadouts or ([], []),
            perks=loadouts is not None,
        )
        matches[match_id].names = names
    sockets.setdefault(match_id, {})[me] = ws
    match = matches[match_id]

    if cancel_grace_timer(match_id, me):
        if match.turn > 0:
            match.log.append(f"{match.names[me]} reconnected")
        await send_to_others(match_id, me, {"type": "OPPONENT_RECONNECTED"})

    other = 1 - me
    if (
        match.turn == 0
        and other not in sockets[match_id]
        and (match_id, other) not in timers
    ):
        # The opponent hasn't arrived yet: the match aborts if they don't within the grace period.
        start_grace_timer(ws.app, match_id, other)

    use_time(match, time.monotonic())
    if len(sockets[match_id]) == 2 and match.turn == 0:
        start_turn(match)
        restart_clock(ws.app, match_id, match)
    await broadcast(match_id)

    try:
        remaining = grace_remaining(match_id, other)
        if match.winner is None and remaining is not None:
            await ws.send_json(
                {"type": "OPPONENT_DISCONNECTED", "grace_seconds": remaining}
            )
        while True:
            try:
                message = await ws.receive_json()
                if isinstance(message, dict) and message.get("type") == "DRAFT_UPDATE":
                    # no state change: no broadcast, and the clock keeps running
                    await update_draft(match_id, match, me, message.get("positions"))
                    continue
                if match.turn == 0:
                    raise ValueError("Waiting for the other player.")
                if match.winner is not None:
                    raise ValueError("Match is already over.")
                # Time may have run out before this message arrived: settle that first.
                await apply_clock(ws.app, match_id, match)
                if message["type"] == "CAST_WORD":
                    cast_word(match, me, message["positions"], WORDS)
                elif message["type"] == "APPLY_PERK":
                    apply_perk(
                        match, me, message["perk_instance_id"], message["position"]
                    )
                elif message["type"] == "REROLL_PERKS":
                    reroll_perks(match, me)
                elif message["type"] == "SELECT_PERKS":
                    select_perks(match, me, message["perk_ids"])
                elif message["type"] == "PASS_TURN":
                    pass_turn(match, me)
                elif message["type"] == "RESIGN":
                    resign(match, me)
                else:
                    raise ValueError("Unknown action.")
            except (ValueError, KeyError, TypeError) as error:
                await ws.send_json({"type": "ACTION_REJECTED", "reason": str(error)})
                continue
            if message["type"] != "APPLY_PERK":
                # the word was cast, or the turn passed or ended; a perk on a
                # placed glyph keeps it (draft_view reads the changed letter)
                drafts.pop(match_id, None)
            await broadcast(match_id)
            if match.winner is not None:
                await end_match(ws.app, match_id, match)
            else:
                restart_clock(ws.app, match_id, match)
    except WebSocketDisconnect:
        await left(ws, match_id, me)
