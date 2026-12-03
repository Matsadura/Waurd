import secrets
import string
import uuid
from datetime import UTC, datetime, timedelta

from backend.core.exceptions import (
    BadRequestException,
    EntityNotFoundException,
    ForbiddenException,
)
from backend.core.identifiers import user_id_to_bytes
from backend.models.match import (
    Match,
    MatchCast,
    MatchEndReason,
    MatchMode,
    MatchStatus,
)
from backend.game.models import Glyph
from backend.game.rules import attack_of
from backend.repositories.base import BaseRepository
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


def saved_glyphs(glyphs_payload: dict | None) -> list[Glyph]:
    """A saved cast's glyphs, for scoring it again with attack_of. Casts saved
    before glyph effects (PR #36) store {"letter", "damage"} per glyph: every
    glyph then dealt its damage."""
    glyphs = []
    for g in (glyphs_payload or {}).get("glyphs", []):
        if "effect_type" in g:
            glyphs.append(
                Glyph(
                    g["letter"],
                    g["effect_value"],
                    g.get("type", "power"),
                    g["effect_type"],
                    g.get("bonus"),
                )
            )
        else:
            glyphs.append(Glyph(g["letter"], g.get("damage", 0)))
    return glyphs


class MatchRepository(BaseRepository[Match]):
    def __init__(self, session: AsyncSession):
        super().__init__(Match, session)

    async def get_active_match_for_user(self, user_id_bytes: bytes) -> Match | None:
        """Finds the user's active or waiting match. Automatically marks WAITING
        lobbies older than 15 minutes as ABANDONED to unlock the user.

        More than one can exist (two lobby requests racing each other), so this
        returns an ACTIVE match first, else the newest WAITING lobby.
        """
        stmt = (
            select(Match)
            .where(
                Match.status.in_([MatchStatus.WAITING, MatchStatus.ACTIVE]),
                or_(
                    Match.player1_id == user_id_bytes,
                    Match.player2_id == user_id_bytes,
                ),
            )
            .order_by(Match.created_at.desc())
        )
        result = await self.session.execute(stmt)

        open_matches: list[Match] = []
        expired = False
        for match in result.scalars().all():
            if match.status == MatchStatus.WAITING and match.created_at:
                created_at = (
                    match.created_at.replace(tzinfo=UTC)
                    if match.created_at.tzinfo is None
                    else match.created_at
                )
                if (datetime.now(UTC) - created_at) > timedelta(minutes=15):
                    match.status = MatchStatus.ABANDONED
                    expired = True
                    continue
            open_matches.append(match)

        if expired:
            await self.session.flush()

        for match in open_matches:
            if match.status == MatchStatus.ACTIVE:
                return match
        return open_matches[0] if open_matches else None

    async def get_match_by_id(self, match_id_bytes: bytes) -> Match | None:
        """Fetches a match record by its BINARY(16) primary key."""
        stmt = select(Match).where(Match.id == match_id_bytes)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_custom_match(
        self,
        creator_id_bytes: bytes,
        time_control_seconds: int,
        mode: MatchMode = MatchMode.CASUAL,
    ) -> Match:
        """Creates a custom match lobby with an optional 6-character room code."""
        alphabet = string.ascii_uppercase + string.digits
        invite_code = "".join(secrets.choice(alphabet) for _ in range(6))

        match = Match(
            id=uuid.uuid4().bytes,
            player1_id=creator_id_bytes,
            player2_id=None,
            status=MatchStatus.WAITING,
            time_control_seconds=time_control_seconds,
            invite_code=invite_code,
            mode=mode,
        )
        self.session.add(match)
        await self.session.flush()
        await self.session.refresh(match)
        return match

    async def join_match_by_code(
        self,
        joiner_id_bytes: bytes,
        invite_code: str,
    ) -> Match:
        """Finds a WAITING lobby by invite code, assigns player2_id, and activates the match."""
        stmt = (
            select(Match)
            .where(Match.invite_code == invite_code.upper())
            .with_for_update()
        )
        result = await self.session.execute(stmt)
        match = result.scalar_one_or_none()

        if not match:
            raise EntityNotFoundException("Invalid or expired invite code")

        if match.status != MatchStatus.WAITING or match.player2_id is not None:
            raise BadRequestException(
                "This match lobby is already full or no longer available."
            )

        # 1. Validate lobby age (abandon if > 15 minutes old)
        if match.created_at:
            created_at = (
                match.created_at.replace(tzinfo=UTC)
                if match.created_at.tzinfo is None
                else match.created_at
            )
            if (datetime.now(UTC) - created_at) > timedelta(minutes=15):
                match.status = MatchStatus.ABANDONED
                await self.session.flush()
                await self.session.commit()
                raise EntityNotFoundException("Invalid or expired invite code.")

        if match.player1_id == joiner_id_bytes:
            raise BadRequestException("You cannot join your own custom match lobby")

        # Atomic conditional update to guarantee only one join succeeds under concurrency
        update_stmt = (
            update(Match)
            .where(
                Match.id == match.id,
                Match.status == MatchStatus.WAITING,
                Match.player2_id.is_(None),
            )
            .values(
                player2_id=joiner_id_bytes,
                status=MatchStatus.ACTIVE,
                started_at=func.now(),
            )
        )
        res = await self.session.execute(update_stmt)
        if res.rowcount == 0:
            raise BadRequestException(
                "This match lobby is already full or no longer available."
            )

        await self.session.commit()
        await self.session.refresh(match)
        return match

    async def create_pvp_match(
        self,
        match_id_str: str,
        player1_id_str: str,
        player2_id_str: str,
        time_control_seconds: int,
        mode: MatchMode = MatchMode.RANKED,
    ) -> Match:
        """Persists a newly paired PVP match to MySQL using BINARY(16) UUID bytes."""
        match = Match(
            id=user_id_to_bytes(match_id_str),
            player1_id=user_id_to_bytes(player1_id_str),
            player2_id=user_id_to_bytes(player2_id_str),
            status=MatchStatus.ACTIVE,
            time_control_seconds=time_control_seconds,
            mode=mode,
            started_at=func.now(),
        )
        self.session.add(match)
        await self.session.flush()
        await self.session.refresh(match)
        return match

    async def best_words(
        self, match_ids: list[bytes], player_id: bytes
    ) -> dict[bytes, tuple[str, int]]:
        """The player's highest-scoring word in each of these matches, scored
        like the stats (attack_of: its damage glyphs added up); earlier wins a tie."""
        if not match_ids:
            return {}
        casts = await self.session.scalars(
            select(MatchCast)
            .where(MatchCast.match_id.in_(match_ids), MatchCast.player_id == player_id)
            .order_by(MatchCast.turn_number.asc())
        )
        best: dict[bytes, tuple[str, int]] = {}
        for cast in casts:
            score = attack_of(saved_glyphs(cast.glyphs_payload))
            if score > 0 and score > best.get(cast.match_id, ("", 0))[1]:
                best[cast.match_id] = (cast.word_played, score)
        return best

    async def get_casts_for_match(self, match_id_bytes: bytes) -> list:
        """
        Retrieves all recorded turn casts for a match ordered chronologically by turn number.
        """
        # If storing turn logs in a related model/table (e.g., MatchCast or TurnLog)
        stmt = (
            select(MatchCast)
            .where(MatchCast.match_id == match_id_bytes)
            .order_by(MatchCast.turn_number.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def cancel_custom_match(
        self,
        match_id_bytes: bytes,
        user_id_bytes: bytes,
    ) -> Match:
        """
        Cancels a WAITING custom match lobby. Strictly restricted to the lobby creator.
        """
        stmt = select(Match).where(Match.id == match_id_bytes)
        result = await self.session.execute(stmt)
        match = result.scalar_one_or_none()

        if not match:
            raise EntityNotFoundException("Match lobby not found.")

        if match.player1_id != user_id_bytes:
            raise ForbiddenException("Only the lobby creator can cancel this match.")

        if match.status != MatchStatus.WAITING:
            raise BadRequestException(
                "Cannot cancel a match that is not in WAITING status."
            )

        match.status = MatchStatus.ABANDONED
        await self.session.flush()
        await self.session.refresh(match)
        return match

    async def abandon_active_match(
        self, match_id_bytes: bytes, user_id_bytes: bytes
    ) -> Match:
        """
        Abandons an ACTIVE match. This can be used in scenarios where a player leaves or disconnects.
        """
        stmt = select(Match).where(Match.id == match_id_bytes)
        result = await self.session.execute(stmt)
        match = result.scalar_one_or_none()

        if not match:
            raise EntityNotFoundException("Match not found.")

        if match.status != MatchStatus.ACTIVE:
            raise BadRequestException(
                "Cannot abandon a match that is not in ACTIVE status."
            )

        if user_id_bytes not in [match.player1_id, match.player2_id]:
            raise ForbiddenException("You are not a participant in this match.")

        match.status = MatchStatus.ABANDONED
        match.ended_at = func.now()
        await self.session.flush()
        await self.session.refresh(match)
        return match

    async def finish_match(
        self,
        match_id_bytes: bytes,
        winner_seat: int,
        player1_hp: int,
        player2_hp: int,
        total_turns: int,
        end_reason: MatchEndReason,
    ) -> Match:
        """Marks an ACTIVE match FINISHED with its result."""
        match = await self.get_match_by_id(match_id_bytes)
        if match is None or match.status != MatchStatus.ACTIVE:
            raise BadRequestException("Match is not active.")

        match.status = MatchStatus.FINISHED
        match.end_reason = end_reason
        match.winner_id = match.player1_id if winner_seat == 0 else match.player2_id
        match.player1_final_hp = player1_hp
        match.player2_final_hp = player2_hp
        match.total_turns = total_turns
        match.ended_at = func.now()
        await self.session.flush()
        return match

    async def get_by_id(self, match_id: bytes) -> Match | None:
        return await self.get_one_or_none(Match.id == match_id)

    async def get_all_matches_for_user(self, user_id: bytes) -> list[Match]:
        return list(
            await self.list(
                (Match.player1_id == user_id) | (Match.player2_id == user_id),
                order_by=[Match.created_at.desc()],
            )
        )

    async def get_matches_for_user(
        self,
        user_id: bytes,
        skip: int = 0,
        limit: int = 20,
        status: MatchStatus | None = None,
    ) -> tuple[list[Match], int]:
        """A user's matches, newest first, with both players loaded for their names."""
        condition = (Match.player1_id == user_id) | (Match.player2_id == user_id)
        if status is not None:
            condition &= Match.status == status

        # 1. Get total count
        count_stmt = select(func.count()).select_from(Match).where(condition)
        total = (await self.session.execute(count_stmt)).scalar_one()

        # 2. Get paginated items (always include order_by for deterministic pages!)
        stmt = (
            select(Match)
            .options(selectinload(Match.player1), selectinload(Match.player2))
            .where(condition)
            # created_at has one-second precision: the id breaks ties, so a
            # match can't show on two pages or on none
            .order_by(Match.created_at.desc(), Match.id.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        matches = list(result.scalars().all())

        return matches, total
