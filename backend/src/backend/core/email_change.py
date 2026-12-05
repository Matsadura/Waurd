"""One-time links that confirm a new email address, backed by Redis.

The address only changes when the link sent to it is opened, so a typo can
never lock a player out of password resets or two-factor codes.
"""

import hashlib
import json
import secrets

import redis.asyncio as aioredis

from backend.core.identifiers import user_id_to_string


def _digest(token: str) -> str:
    # Only a hash is stored, so reading Redis does not hand out working links.
    return hashlib.sha256(token.encode()).hexdigest()


class EmailChangeStore:
    prefix = "email-change:"

    def __init__(self, redis_client: aioredis.Redis, *, ttl_seconds: int) -> None:
        self.redis = redis_client
        self.ttl = ttl_seconds

    def _token_key(self, digest: str) -> str:
        return f"{self.prefix}token:{digest}"

    def _user_key(self, user_id: bytes | str) -> str:
        return f"{self.prefix}user:{user_id_to_string(user_id)}"

    async def create_token(self, user_id: bytes | str, new_email: str) -> str:
        """Issue a link for one new address. An earlier pending link stops working."""
        await self.revoke(user_id)
        token = secrets.token_urlsafe(32)
        digest = _digest(token)
        payload = json.dumps(
            {"user_id": user_id_to_string(user_id), "email": new_email}
        )
        await self.redis.set(self._token_key(digest), payload, ex=self.ttl)
        await self.redis.set(self._user_key(user_id), digest, ex=self.ttl)
        return token

    async def consume_token(self, token: str) -> tuple[str, str] | None:
        """Return (user id, new email) for a valid token and spend it, else None."""
        # GETDEL is atomic, so two requests with the same link cannot both win.
        raw = await self.redis.getdel(self._token_key(_digest(token)))
        if not raw:
            return None
        data = json.loads(raw)
        await self.redis.delete(self._user_key(data["user_id"]))
        return data["user_id"], data["email"]

    async def revoke(self, user_id: bytes | str) -> None:
        digest = await self.redis.get(self._user_key(user_id))
        if digest:
            await self.redis.delete(self._token_key(digest))
        await self.redis.delete(self._user_key(user_id))
