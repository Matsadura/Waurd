# app/repositories/user.py
from collections.abc import Sequence

from backend.models.friendship import Friendship, FriendshipStatus
from backend.models.user import OAuthProvider, User
from backend.models.user_stats import UserStats
from backend.repositories.base import BaseRepository
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

# from sqlalchemy.orm import selectinload


def escape_like(text: str) -> str:
    """% and _ in a username are letters to find, not wildcards (use escape="\\")."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class UserRepository(BaseRepository[User]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(User, session)

    async def get_by_email(self, email: str) -> User | None:
        return await self.get_one_or_none(User.email == email)

    async def get_by_username(self, username: str) -> User | None:
        return await self.get_one_or_none(User.username == username)

    async def get_by_oauth_id(self, provider_id: str) -> User | None:
        return await self.get_one_or_none(
            User.oauth_provider == OAuthProvider.GOOGLE,
            User.oauth_id == provider_id,
        )

    async def search_by_username(
        self, query: str, viewer_id: bytes, skip: int = 0, limit: int = 20
    ) -> tuple[list[tuple[User, int | None]], int]:
        """Players whose username contains `query` (any case), with their Elo,
        and how many there are. The exact name comes first, then names that
        start with it, then the rest A to Z. The viewer and players with a
        block either way are left out."""
        escaped = escape_like(query)
        blocked = (
            select(Friendship.id)
            .where(
                Friendship.status == FriendshipStatus.BLOCKED,
                or_(
                    and_(
                        Friendship.requester_id == viewer_id,
                        Friendship.addressee_id == User.id,
                    ),
                    and_(
                        Friendship.addressee_id == viewer_id,
                        Friendship.requester_id == User.id,
                    ),
                ),
            )
            .exists()
        )
        conditions = [
            User.username.ilike(f"%{escaped}%", escape="\\"),
            User.id != viewer_id,
            ~blocked,
        ]

        total = (
            await self.session.execute(
                select(func.count()).select_from(User).where(*conditions)
            )
        ).scalar_one()

        closeness = case(
            (func.lower(User.username) == query.lower(), 0),
            (User.username.ilike(f"{escaped}%", escape="\\"), 1),
            else_=2,
        )
        rows = await self.session.execute(
            select(User, UserStats.rating_elo)
            .outerjoin(UserStats, UserStats.user_id == User.id)
            .where(*conditions)
            .order_by(closeness, User.username.asc())
            .offset(skip)
            .limit(limit)
        )
        return [(user, elo) for user, elo in rows.all()], total

    async def search_online_by_query(
        self,
        query: str,
        limit: int = 20,
        offset: int = 0,
    ) -> Sequence[User]:
        pattern = f"%{query}%"
        return await self.list(
            User.is_online.is_(True),
            or_(User.email.ilike(pattern)),
            order_by=[User.created_at.desc()],
            limit=limit,
            offset=offset,
        )
