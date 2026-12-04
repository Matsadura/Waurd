import asyncio
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.core.matchmaking_store import MatchmakingQueueStore
from backend.game.balance import (
    ELO_DIFF_CAP,
    ELO_DIFF_GROWTH,
    ELO_DIFF_GROWTH_EVERY_SECONDS,
    MAX_ALLOWED_ELO_DIFF,
    TIME_CONTROLS,
)
from backend.models.match import MatchMode
from backend.repositories.match import MatchRepository

logger = logging.getLogger(__name__)


def allowed_elo_diff(a: dict, b: dict, now: datetime) -> int:
    """How far apart two ranked tickets may be, from the longer wait of the two."""
    waited = 0.0
    for ticket in (a, b):
        queued_at = ticket.get("queued_at")
        if queued_at:
            waited = max(
                waited, (now - datetime.fromisoformat(queued_at)).total_seconds()
            )
    steps = int(waited // ELO_DIFF_GROWTH_EVERY_SECONDS)
    return min(MAX_ALLOWED_ELO_DIFF + steps * ELO_DIFF_GROWTH, ELO_DIFF_CAP)


class MatchmakerWorker:
    def __init__(
        self,
        queue_store: MatchmakingQueueStore,
        session_factory: async_sessionmaker[AsyncSession],
        time_controls: list[int] | None = None,
    ):
        self.queue_store = queue_store
        self.session_factory = session_factory
        self.time_controls = time_controls or list(TIME_CONTROLS)

    async def process_queue_for_time_control(
        self, time_control: int, mode: str = MatchMode.RANKED.value
    ) -> None:
        """Pair the players waiting in one mode's queue for one time control."""
        queue = self.queue_store.queue_name(mode, time_control)
        queue_key = self.queue_store._queue_key(queue)
        raw_user_ids = await self.queue_store.redis.lrange(queue_key, 0, 99)

        if not raw_user_ids:
            return

        candidates: list[dict] = []
        dead_uids: list[str] = []
        seen: set[str] = set()

        for raw_uid in raw_user_ids:
            uid_str = raw_uid.decode("utf-8") if isinstance(raw_uid, bytes) else raw_uid
            # A user can appear twice after a ticket expired and they rejoined;
            # counting them twice would pair them with themselves.
            if uid_str in seen:
                continue
            seen.add(uid_str)
            ticket = await self.queue_store.get_user_ticket(uid_str)

            in_queue = (
                ticket is not None and self.queue_store.ticket_queue(ticket) == queue
            )
            if in_queue and ticket.get("status") == "QUEUED":
                candidates.append(ticket)
            elif not in_queue:
                dead_uids.append(uid_str)

        # Evict expired tickets or users who switched to another queue
        for dead_uid in dead_uids:
            await self.queue_store.redis.lrem(queue_key, 0, dead_uid)

        if len(candidates) < 2:
            return

        # Sort candidate pool ascending by Elo rating
        candidates.sort(key=lambda p: p.get("elo", 1000))

        # Walk the sorted pool and pair neighbours. When a pair is too far apart,
        # move on by one so the higher player can still pair with the next one.
        now = datetime.now(UTC)
        index = 0
        while index < len(candidates) - 1:
            player_a = candidates[index]
            player_b = candidates[index + 1]

            # casual pairs anyone: no rating is at stake
            if mode == MatchMode.RANKED.value and abs(
                player_a.get("elo", 1000) - player_b.get("elo", 1000)
            ) > allowed_elo_diff(player_a, player_b, now):
                index += 1
                continue
            index += 2

            match_id = str(uuid.uuid4())
            p1_id = player_a["user_id"]
            p2_id = player_b["user_id"]

            # 1. Atomically lock both candidates in Redis for 10s
            claimed = await self.queue_store.claim_pair(p1_id, p2_id, queue)
            if not claimed:
                continue

            # 2. Persist match in MySQL, then immediately delete Redis queue state
            try:
                async with self.session_factory() as db:
                    match_repo = MatchRepository(db)
                    await match_repo.create_pvp_match(
                        match_id_str=match_id,
                        player1_id_str=p1_id,
                        player2_id_str=p2_id,
                        time_control_seconds=time_control,
                        mode=MatchMode(mode),
                    )
                    await db.commit()

                await self.queue_store.finalize_matched_pair(
                    p1_id, p2_id, queue, match_id=match_id
                )
            except Exception as e:
                logger.error(
                    f"Failed to persist PvP match {match_id} for {p1_id} vs {p2_id}: {e}"
                )
                # Put both back in the queue instead of letting the claim expire.
                await self.queue_store.release_pair(p1_id, p2_id)
            else:
                # the usual wait shown before queueing; never undoes the match
                now = datetime.now(UTC)
                for ticket in (player_a, player_b):
                    queued_at = datetime.fromisoformat(ticket["queued_at"])
                    await self.queue_store.record_wait(
                        mode, (now - queued_at).total_seconds()
                    )

    async def start_loop(self) -> None:
        """Runs continuous queue sweeps every second."""
        while True:
            try:
                for mode in MatchMode:
                    for time_control in self.time_controls:
                        await self.process_queue_for_time_control(
                            time_control, mode.value
                        )
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Matchmaker worker error: {e}")

            await asyncio.sleep(1)
