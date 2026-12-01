from backend.models.friendship import Friendship, FriendshipStatus
from backend.models.user import User
from backend.repositories.base import BaseRepository
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession


class FriendshipRepository(BaseRepository[Friendship]):
    def __init__(self, session: AsyncSession):
        super().__init__(Friendship, session)

    async def get_by_users(
        self, user1_bytes: bytes, user2_bytes: bytes
    ) -> Friendship | None:
        """Finds any existing friendship relationship between two users in either direction."""
        stmt = select(Friendship).where(
            or_(
                and_(
                    Friendship.requester_id == user1_bytes,
                    Friendship.addressee_id == user2_bytes,
                ),
                and_(
                    Friendship.requester_id == user2_bytes,
                    Friendship.addressee_id == user1_bytes,
                ),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def accepted_friend_ids(self, user_id: bytes) -> list[bytes]:
        """Every accepted friend's id, in either direction."""
        rows = await self.session.execute(
            select(Friendship.requester_id, Friendship.addressee_id).where(
                or_(
                    Friendship.requester_id == user_id,
                    Friendship.addressee_id == user_id,
                ),
                Friendship.status == FriendshipStatus.ACCEPTED,
            )
        )
        return [a if b == user_id else b for a, b in rows]

    async def get_accepted_friends(
        self, user_id: bytes, skip: int = 0, limit: int = 20, query: str | None = None
    ) -> tuple[list[User], int]:
        """A page of friends, online ones first, then by username. `query` keeps
        friends whose username contains it (any case), before paging, so the
        total counts only the matches."""
        friend = or_(
            (Friendship.requester_id == user_id) & (User.id == Friendship.addressee_id),
            (Friendship.addressee_id == user_id) & (User.id == Friendship.requester_id),
        )
        conditions = [Friendship.status == FriendshipStatus.ACCEPTED]
        if query:
            # % and _ in a username are letters to find, not wildcards
            escaped = (
                query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            )
            conditions.append(User.username.ilike(f"%{escaped}%", escape="\\"))

        count_stmt = (
            select(func.count())
            .select_from(User)
            .join(Friendship, friend)
            .where(*conditions)
        )
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = (
            select(User)
            .join(Friendship, friend)
            .where(*conditions)
            .order_by(User.is_online.desc(), User.username.asc())
            .offset(skip)
            .limit(limit)
        )
        friends = list((await self.session.execute(stmt)).scalars().all())
        return friends, total

    async def get_pending_requests_by_direction(
        self, user_id: bytes, direction: str, skip: int = 0, limit: int = 20
    ) -> tuple[list[tuple[User, Friendship]], int]:
        """The other player and the request itself, newest first."""
        if direction == "incoming":
            condition = (Friendship.addressee_id == user_id) & (
                Friendship.status == FriendshipStatus.PENDING
            )
            user_join = User.id == Friendship.requester_id
        else:
            condition = (Friendship.requester_id == user_id) & (
                Friendship.status == FriendshipStatus.PENDING
            )
            user_join = User.id == Friendship.addressee_id

        count_stmt = select(func.count()).select_from(Friendship).where(condition)
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = (
            select(User, Friendship)
            .join(Friendship, user_join)
            .where(condition)
            .order_by(Friendship.created_at.desc(), Friendship.id.desc())
            .offset(skip)
            .limit(limit)
        )
        rows = [tuple(row) for row in (await self.session.execute(stmt)).all()]
        return rows, total
