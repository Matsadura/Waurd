import json
import uuid
from datetime import UTC, datetime

from redis.asyncio import Redis

from backend.core.exceptions import BadRequestException
from backend.game.balance import DECLINE_LOCKOUT_SECONDS

# A queue is one mode and one time control, e.g. "CASUAL:300". Tickets saved
# before modes existed have no "queue" field: they were ranked.
# Script 1: Atomic Queue Join, switching queues when the mode or clock changes
LUA_JOIN_QUEUE = """
local user_key = KEYS[1]
local new_queue_key = KEYS[2]
local user_id = ARGV[1]
local ticket_json = ARGV[2]
local ttl = tonumber(ARGV[3])
local new_queue = ARGV[4]
local expected_old_queue = ARGV[5]

local existing_raw = redis.call("GET", user_key)
if existing_raw then
    local existing = cjson.decode(existing_raw)

    if existing["status"] == "MATCHED" or existing["status"] == "CLAIMING"
        or existing["status"] == "FOUND" then
        return "ERR_ALREADY_MATCHED"
    end

    local old_queue = existing["queue"] or ("RANKED:" .. tostring(existing["time_control_seconds"]))
    if old_queue == new_queue then
        return existing_raw
    end

    if expected_old_queue == "" or old_queue ~= expected_old_queue then
        return "ERR_RETRY"
    end

    -- Atomically remove user from their previous queue
    local old_queue_key = KEYS[3]
    redis.call("LREM", old_queue_key, 0, user_id)
end

redis.call("SET", user_key, ticket_json, "EX", ttl)
redis.call("RPUSH", new_queue_key, user_id)
return ticket_json
"""

# Script 2: Atomic Queue Cancellation
LUA_CANCEL_QUEUE = """
local user_key = KEYS[1]
local queue_key = KEYS[2]
local user_id = ARGV[1]
local expected_queue = ARGV[2]

local ticket_raw = redis.call("GET", user_key)
if not ticket_raw then
    return 0
end

local ticket = cjson.decode(ticket_raw)
if ticket["status"] ~= "QUEUED" then
    return 0
end

local queue = ticket["queue"] or ("RANKED:" .. tostring(ticket["time_control_seconds"]))
if queue ~= expected_queue then
    return 0
end

redis.call("DEL", user_key)
redis.call("LREM", queue_key, 0, user_id)
return 1
"""

# Script 3: Atomic Two-Player Claim Lock (10s TTL while MySQL commits)
LUA_CLAIM_PAIR = """
local p1_key = KEYS[1]
local p2_key = KEYS[2]
local expected_queue = ARGV[1]

local raw1 = redis.call("GET", p1_key)
local raw2 = redis.call("GET", p2_key)
if not raw1 or not raw2 then
    return nil
end

local t1 = cjson.decode(raw1)
local t2 = cjson.decode(raw2)

local q1 = t1["queue"] or ("RANKED:" .. tostring(t1["time_control_seconds"]))
local q2 = t2["queue"] or ("RANKED:" .. tostring(t2["time_control_seconds"]))
if t1["status"] ~= "QUEUED" or q1 ~= expected_queue then
    return nil
end
if t2["status"] ~= "QUEUED" or q2 ~= expected_queue then
    return nil
end

t1["status"] = "CLAIMING"
t2["status"] = "CLAIMING"

redis.call("SET", p1_key, cjson.encode(t1), "EX", 10)
redis.call("SET", p2_key, cjson.encode(t2), "EX", 10)
return 1
"""

# Ready checks: a hash per check (p1, p2, a1, a2, state, deadline), plus a
# sorted set of open checks by deadline for the worker to sweep.
# Script 4: one player accepts, while the check is open and not past its deadline
LUA_READY_ACCEPT = """
local check = KEYS[1]
if redis.call("HGET", check, "state") ~= "OPEN" then
    return "GONE"
end
if tonumber(redis.call("HGET", check, "deadline")) < tonumber(ARGV[2]) then
    return "GONE"
end
local slot = nil
if redis.call("HGET", check, "p1") == ARGV[1] then
    slot = "a1"
elseif redis.call("HGET", check, "p2") == ARGV[1] then
    slot = "a2"
else
    return "GONE"
end
redis.call("HSET", check, slot, "1")
return "OK"
"""

# Script 5: move an open check to a final state, once. STARTING needs both
# accepts; CLOSED (a decline or the deadline) does not. Returns 1 if it moved.
LUA_READY_SETTLE = """
local check = KEYS[1]
if redis.call("HGET", check, "state") ~= "OPEN" then
    return 0
end
if ARGV[1] == "STARTING" and (redis.call("HGET", check, "a1") ~= "1"
        or redis.call("HGET", check, "a2") ~= "1") then
    return 0
end
redis.call("HSET", check, "state", ARGV[1])
return 1
"""

READY_CHECKS_KEY = "matchmaking:ready-checks"

WAITS_KEPT = 20  # recent waits per mode behind the usual wait


class MatchmakingQueueStore:
    def __init__(self, redis_client: Redis):
        self.redis = redis_client
        self._join_script = self.redis.register_script(LUA_JOIN_QUEUE)
        self._cancel_script = self.redis.register_script(LUA_CANCEL_QUEUE)
        self._claim_pair_script = self.redis.register_script(LUA_CLAIM_PAIR)
        self._ready_accept_script = self.redis.register_script(LUA_READY_ACCEPT)
        self._ready_settle_script = self.redis.register_script(LUA_READY_SETTLE)

    def _user_key(self, user_id_str: str) -> str:
        return f"matchmaking:user:{user_id_str}"

    @staticmethod
    def queue_name(mode: str, time_control: int) -> str:
        """One queue per mode and time control: players only meet their own."""
        return f"{mode}:{time_control}"

    @staticmethod
    def ticket_queue(ticket: dict) -> str:
        """A ticket's queue; tickets from before modes existed were ranked."""
        return ticket.get("queue") or f"RANKED:{ticket['time_control_seconds']}"

    def _queue_key(self, queue: str) -> str:
        return f"matchmaking:queue:{queue}"

    async def add_to_queue(
        self,
        user_id_str: str,
        time_control: int,
        user_elo: int,
        mode: str = "RANKED",
    ) -> dict:
        """
        Adds a user to the queue for this mode and time control.
        If already queued in another one, atomically removes them from the old
        queue before joining the new one.
        """
        queue = self.queue_name(mode, time_control)
        user_key = self._user_key(user_id_str)
        new_queue_key = self._queue_key(queue)

        ticket_data = {
            "ticket_id": str(uuid.uuid4()),
            "user_id": user_id_str,
            "mode": mode,
            "queue": queue,
            "time_control_seconds": time_control,
            "elo": user_elo,
            "status": "QUEUED",
            "queued_at": datetime.now(UTC).isoformat(),
            "matched_match_id": None,
        }
        ticket_json = json.dumps(ticket_data)

        old = await self.get_user_ticket(user_id_str)
        if old and "queue" not in old and old.get("status") == "QUEUED":
            # queued before match modes, in a list the worker no longer reads
            await self.redis.delete(user_key)
            await self.redis.lrem(
                f"matchmaking:queue:{old.get('time_control_seconds')}", 0, user_id_str
            )

        for _ in range(2):
            existing = await self.get_user_ticket(user_id_str)
            keys = [user_key, new_queue_key]
            expected_old_queue = ""

            if existing:
                if existing.get("status") in ("MATCHED", "CLAIMING"):
                    raise BadRequestException(
                        "You have already been matched into a game."
                    )

                if existing.get("time_control_seconds") is not None:
                    old_queue = self.ticket_queue(existing)
                    if old_queue == queue:
                        return existing
                    keys.append(self._queue_key(old_queue))
                    expected_old_queue = old_queue

            res_raw = await self._join_script(
                keys=keys,
                args=[user_id_str, ticket_json, 600, queue, expected_old_queue],
            )

            if isinstance(res_raw, bytes):
                res_raw = res_raw.decode("utf-8")

            if res_raw == "ERR_RETRY":
                continue
            if res_raw == "ERR_ALREADY_MATCHED":
                raise BadRequestException("You have already been matched into a game.")
            if res_raw is None:
                raise BadRequestException(
                    "Failed to process matchmaking queue request."
                )

            try:
                return json.loads(res_raw)
            except (json.JSONDecodeError, TypeError):
                raise BadRequestException("Invalid data returned from queue engine.")

        raise BadRequestException("Concurrent queue update detected. Please try again.")

    async def cancel_queue(
        self, user_id_str: str, time_control: int | None = None
    ) -> bool:
        """Atomically removes a user from their active queue and deletes their ticket."""
        existing = await self.get_user_ticket(user_id_str)
        if not existing:
            return False

        active_tc = existing.get("time_control_seconds")
        if active_tc is None:
            return False

        if time_control is not None and int(active_tc) != time_control:
            return False

        queue = self.ticket_queue(existing)
        res = await self._cancel_script(
            keys=[self._user_key(user_id_str), self._queue_key(queue)],
            args=[user_id_str, queue],
        )
        return bool(res)

    async def claim_pair(
        self, player1_id_str: str, player2_id_str: str, queue: str
    ) -> bool:
        """Atomically locks two QUEUED players for 10s while the DB match is committed."""
        res = await self._claim_pair_script(
            keys=[self._user_key(player1_id_str), self._user_key(player2_id_str)],
            args=[queue],
        )
        return bool(res)

    async def release_pair(self, player1_id_str: str, player2_id_str: str) -> None:
        """Return claimed players to QUEUED when their match could not be saved."""
        for uid in (player1_id_str, player2_id_str):
            ticket = await self.get_user_ticket(uid)
            if ticket and ticket.get("status") in ("CLAIMING", "FOUND"):
                ticket["status"] = "QUEUED"
                ticket.pop("ready_id", None)
                ticket.pop("ready_deadline", None)
                await self.redis.set(self._user_key(uid), json.dumps(ticket), ex=600)

    async def clear_matched_ticket(self, user_id_str: str) -> None:
        """Forget a MATCHED ticket once its match is over, so the player can
        queue or host again right away."""
        ticket = await self.get_user_ticket(user_id_str)
        if ticket and ticket.get("status") == "MATCHED":
            await self.redis.delete(self._user_key(user_id_str))

    async def is_waiting_in_queue(self, user_id_str: str) -> bool:
        """True while the user is queued or being paired, not after a match."""
        ticket = await self.get_user_ticket(user_id_str)
        return bool(ticket and ticket.get("status") in ("QUEUED", "CLAIMING", "FOUND"))

    # Ready checks -----------------------------------------------------------

    def _ready_key(self, ready_id: str) -> str:
        return f"matchmaking:ready:{ready_id}"

    def _lockout_key(self, user_id_str: str) -> str:
        return f"matchmaking:lockout:{user_id_str}"

    async def open_ready_check(
        self, player1_id_str: str, player2_id_str: str, queue: str, seconds: int
    ) -> str:
        """Ask two claimed players to accept their match. Both tickets become
        FOUND; they stay in the queue list so a player who accepted can go back
        to QUEUED with their place and wait kept."""
        ready_id = str(uuid.uuid4())
        deadline = datetime.now(UTC).timestamp() + seconds
        keep = seconds + 60  # a check nobody settles still goes away
        pipe = self.redis.pipeline()
        pipe.hset(
            self._ready_key(ready_id),
            mapping={
                "p1": player1_id_str,
                "p2": player2_id_str,
                "queue": queue,
                "a1": "0",
                "a2": "0",
                "state": "OPEN",
                "deadline": deadline,
            },
        )
        pipe.expire(self._ready_key(ready_id), keep)
        pipe.zadd(READY_CHECKS_KEY, {ready_id: deadline})
        for uid in (player1_id_str, player2_id_str):
            ticket = await self.get_user_ticket(uid)
            if ticket is None:
                continue
            ticket["status"] = "FOUND"
            ticket["ready_id"] = ready_id
            ticket["ready_deadline"] = datetime.fromtimestamp(deadline, UTC).isoformat()
            pipe.set(self._user_key(uid), json.dumps(ticket), ex=keep)
        await pipe.execute()
        return ready_id

    async def get_ready_check(self, ready_id: str) -> dict | None:
        check = await self.redis.hgetall(self._ready_key(ready_id))
        if not check:
            return None
        return {
            (k.decode() if isinstance(k, bytes) else k): (
                v.decode() if isinstance(v, bytes) else v
            )
            for k, v in check.items()
        }

    async def open_ready_ids(self) -> list[str]:
        ids = await self.redis.zrange(READY_CHECKS_KEY, 0, -1)
        return [i.decode() if isinstance(i, bytes) else i for i in ids]

    async def accept_ready(self, user_id_str: str) -> bool:
        """Accept the match found for this player. False when there is no open
        check for them (it timed out, or the other player declined)."""
        ticket = await self.get_user_ticket(user_id_str)
        if not ticket or ticket.get("status") != "FOUND":
            return False
        result = await self._ready_accept_script(
            keys=[self._ready_key(ticket["ready_id"])],
            args=[user_id_str, datetime.now(UTC).timestamp()],
        )
        return (result.decode() if isinstance(result, bytes) else result) == "OK"

    async def claim_ready_start(self, ready_id: str) -> bool:
        """Both accepted: claim the check so exactly one caller starts it."""
        return bool(
            await self._ready_settle_script(
                keys=[self._ready_key(ready_id)], args=["STARTING"]
            )
        )

    async def close_ready_check(
        self, ready_id: str, declined_by: str | None = None
    ) -> bool:
        """End a check without a match, after a decline or at its deadline.
        The player who declined, or who did not accept in time, leaves the queue
        and, in ranked, is locked out for a short while. The other goes back to
        QUEUED with their queued_at kept. False if the check had already ended."""
        moved = await self._ready_settle_script(
            keys=[self._ready_key(ready_id)], args=["CLOSED"]
        )
        await self.redis.zrem(READY_CHECKS_KEY, ready_id)
        if not moved:
            return False
        check = await self.get_ready_check(ready_id) or {}
        mode = check.get("queue", "").split(":")[0]
        for slot in ("1", "2"):
            uid = check.get(f"p{slot}")
            if not uid:
                continue
            ticket = await self.get_user_ticket(uid)
            if not ticket or ticket.get("ready_id") != ready_id:
                continue
            # back in line: after a decline, the other player; after the
            # deadline, whoever accepted
            accepted = check.get(f"a{slot}") == "1"
            if uid != declined_by and (declined_by is not None or accepted):
                ticket["status"] = "QUEUED"
                ticket.pop("ready_id", None)
                ticket.pop("ready_deadline", None)
                await self.redis.set(self._user_key(uid), json.dumps(ticket), ex=600)
            else:
                await self.redis.delete(self._user_key(uid))
                await self.redis.lrem(
                    self._queue_key(self.ticket_queue(ticket)), 0, uid
                )
                if mode == "RANKED":
                    await self.redis.set(
                        self._lockout_key(uid), "1", ex=DECLINE_LOCKOUT_SECONDS
                    )
        await self.redis.delete(self._ready_key(ready_id))
        return True

    async def end_ready_check(self, ready_id: str) -> None:
        """Forget a check whose match was started (or could not be)."""
        await self.redis.zrem(READY_CHECKS_KEY, ready_id)
        await self.redis.delete(self._ready_key(ready_id))

    async def ranked_lockout_seconds(self, user_id_str: str) -> int:
        """Seconds left before this player may queue for ranked again."""
        return max(0, await self.redis.ttl(self._lockout_key(user_id_str)))

    async def finalize_matched_pair(
        self,
        player1_id_str: str,
        player2_id_str: str,
        queue: str,
        match_id: str | None = None,
    ) -> None:
        """Removes players from queue list and updates their ticket status to MATCHED in Redis for 60s."""
        queue_key = self._queue_key(queue)
        pipe = self.redis.pipeline()
        pipe.lrem(queue_key, 0, player1_id_str)
        pipe.lrem(queue_key, 0, player2_id_str)

        for uid in (player1_id_str, player2_id_str):
            user_key = self._user_key(uid)
            raw = await self.redis.get(user_key)
            if raw:
                try:
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8")
                    data = json.loads(raw)
                    data["status"] = "MATCHED"
                    if match_id:
                        data["matched_match_id"] = match_id
                    pipe.set(user_key, json.dumps(data), ex=60)
                except (json.JSONDecodeError, TypeError, KeyError):
                    pipe.delete(user_key)
            else:
                pipe.delete(user_key)

        await pipe.execute()

    def _waits_key(self, mode: str) -> str:
        return f"matchmaking:waits:{mode}"

    async def record_wait(self, mode: str, seconds: float) -> None:
        """Remember how long a player of this mode waited for a match: the last
        WAITS_KEPT waits make the usual wait shown before queueing."""
        key = self._waits_key(mode)
        await self.redis.lpush(key, round(max(0.0, seconds)))
        await self.redis.ltrim(key, 0, WAITS_KEPT - 1)

    async def typical_wait(self, mode: str) -> int | None:
        """The median of the recent waits in this mode; None before any match."""
        waits = sorted(
            int(w) for w in await self.redis.lrange(self._waits_key(mode), 0, -1)
        )
        return waits[len(waits) // 2] if waits else None

    async def get_user_ticket(self, user_id_str: str) -> dict | None:
        """Fetches the single active queue ticket for a user."""
        raw_data = await self.redis.get(self._user_key(user_id_str))
        if not raw_data:
            return None

        if isinstance(raw_data, bytes):
            raw_data = raw_data.decode("utf-8")

        try:
            return json.loads(raw_data)
        except (json.JSONDecodeError, TypeError):
            return None
