import json
import secrets
from typing import Any

import redis.asyncio as aioredis

from backend.core.identifiers import user_id_to_string


class RedisSessionStore:
    def __init__(
        self, redis_client: aioredis.Redis, ttl_seconds: int = 86400 * 7
    ) -> None:
        self.redis = redis_client
        self.ttl = ttl_seconds
        self.prefix = "session:"

    def _key(self, session_id: str) -> str:
        return f"{self.prefix}{session_id}"

    def _user_key(self, user_id: bytes | str) -> str:
        # outside the session: prefix, so nothing mistakes it for a session
        return f"user-sessions:{user_id_to_string(user_id)}"

    def _oauth_state_key(self, state: str) -> str:
        return f"{self.prefix}oauth-state:{state}"

    async def create_session(
        self, user_id: bytes | str, metadata: dict[str, Any] | None = None
    ) -> str:
        """Generate a cryptographically secure 256-bit token and persist session state."""
        session_id = secrets.token_urlsafe(32)
        payload = {
            "user_id": user_id_to_string(user_id),
            "metadata": metadata or {},
        }
        await self.redis.set(
            self._key(session_id),
            json.dumps(payload),
            ex=self.ttl,
        )
        # each user's session ids, so signing out everywhere needn't scan Redis
        await self.redis.sadd(self._user_key(user_id), session_id)
        await self.redis.expire(self._user_key(user_id), self.ttl)
        return session_id

    async def get_session(self, session_id: str) -> dict[str, Any] | None:
        """Fetch session and renew TTL (sliding window expiration)."""
        data = await self.redis.get(self._key(session_id))
        if not data:
            return None

        # Extend lease on active access; the user's list lives as long. The
        # sadd also adds sessions made before the list existed.
        session = json.loads(data)
        await self.redis.expire(self._key(session_id), self.ttl)
        await self.redis.sadd(self._user_key(session["user_id"]), session_id)
        await self.redis.expire(self._user_key(session["user_id"]), self.ttl)
        return session

    async def session_exists(self, session_id: str) -> bool:
        """Whether the session is still valid, without extending it: for
        checks that aren't the user doing something."""
        return bool(await self.redis.exists(self._key(session_id)))

    async def delete_session(self, session_id: str) -> str | None:
        """Revoke a single session; returns its user's id, None if it was gone."""
        data = await self.redis.getdel(self._key(session_id))
        if not data:
            return None
        user_id: str = json.loads(data)["user_id"]
        await self.redis.srem(self._user_key(user_id), session_id)
        return user_id

    async def delete_all_user_sessions(self, user_id: bytes | str) -> None:
        """Revoke all sessions for a specific user (e.g., password reset)."""
        session_ids = await self.redis.smembers(self._user_key(user_id))
        if session_ids:  # ids of sessions that already expired are harmless
            await self.redis.delete(*(self._key(s) for s in session_ids))
        await self.redis.delete(self._user_key(user_id))

    async def create_oauth_state(self, state: str, ttl_seconds: int) -> None:
        """Store a short-lived, single-use OAuth state value."""
        await self.redis.set(
            self._oauth_state_key(state),
            "1",
            ex=ttl_seconds,
        )

    async def consume_oauth_state(self, state: str) -> bool:
        """Consume an OAuth state value exactly once."""
        return bool(await self.redis.getdel(self._oauth_state_key(state)))

    async def refresh_session(self, session_id: str) -> bool:
        """Refresh the TTL and report whether the session still exists."""
        return await self.get_session(session_id) is not None
