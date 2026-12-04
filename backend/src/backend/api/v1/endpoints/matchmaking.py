import uuid

from backend.api.dependencies.auth import (
    get_current_user,
    get_redis,
)
from backend.core.dependencies import get_matchmaking_queue
from backend.core.exceptions import (
    BadRequestException,
    EntityNotFoundException,
    ForbiddenException,
)
from backend.core.identifiers import (
    parse_user_id,
    user_id_to_bytes,
    user_id_to_string,
)
from backend.core.matchmaking_store import MatchmakingQueueStore
from backend.db.session import get_db
from backend.models.user import User
from backend.game.achievements import ACHIEVEMENTS
from backend.game.calculations import level_progress, xp_to_next
from backend.game.rules import attack_of
from backend.models.friendship import FriendshipStatus
from backend.models.match import Match, MatchMode
from backend.models.notification import Notification, NotificationKind
from backend.repositories.friendship import FriendshipRepository
from backend.models.match_result import MatchResult
from backend.repositories.match import MatchRepository, MatchStatus, saved_glyphs
from backend.repositories.user import UserRepository
from backend.repositories.user_stats import UserStatsRepository
from backend.schemas.matchmaking import (
    ChallengeRequest,
    CustomMatchCreateRequest,
    CustomMatchResponse,
    JoinMatchRequest,
    MatchCastResponse,
    MatchDetailResponse,
    MatchmakingOverviewResponse,
    MatchPlayerResponse,
    AchievementProgressResponse,
    LevelProgressResponse,
    MatchResultResponse,
    MatchStatusEnum,
    ResultSideResponse,
    WordOfTheDuelResponse,
    QueueJoinRequest,
    QueueLeaveRequest,
    QueueStatusEnum,
    QueueTicketResponse,
)
from backend.ws.chat_ws import (
    notify_challenge,
    notify_challenge_declined,
    player,
)
from backend.ws.match_ws import resign_live
from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from redis.asyncio import Redis
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/matchmaking", tags=["Matchmaking & Matches"])


@router.post(
    "/queue",
    response_model=QueueTicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Join matchmaking queue",
)
async def join_queue(
    payload: QueueJoinRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
    redis: Redis = Depends(get_redis),
):
    """
    Join the matchmaking pool for one mode and time control: players are only
    paired with others in the same queue. Ranked pairs players within 200 Elo;
    casual pairs anyone.
    """
    # 1. Ensure user is not currently in an active or waiting match in DB
    match_repo = MatchRepository(db)
    active_match = await match_repo.get_active_match_for_user(current_user.id)
    if active_match:
        raise BadRequestException(
            "Cannot queue while currently in an active or pending match"
        )

    # 2. Add user to Redis matchmaking queue
    user_id_str = user_id_to_string(current_user.id)
    queue_store = MatchmakingQueueStore(redis)
    if payload.mode == MatchMode.RANKED:
        wait = await queue_store.ranked_lockout_seconds(user_id_str)
        if wait:
            raise BadRequestException(
                "You turned down a ranked match. You can search for ranked "
                f"again in {wait} seconds, or play Casual now."
            )
    ticket = await queue_store.add_to_queue(
        user_id_str,
        payload.time_control_seconds,
        await UserStatsRepository(db).get_rating(current_user.id),
        payload.mode.value,
    )

    return QueueTicketResponse(**ticket)


@router.delete(
    "/queue",
    status_code=status.HTTP_200_OK,
    summary="Leave matchmaking pool",
)
async def leave_queue(
    payload: QueueLeaveRequest,
    current_user: User = Depends(get_current_user),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    """Atomically removes user from the matchmaking queue and deletes their
    ticket. Leaving while a match is found declines it."""
    user_id_str = user_id_to_string(current_user.id)
    ticket = await queue_store.get_user_ticket(user_id_str)
    if ticket and ticket.get("status") == "FOUND":
        await queue_store.close_ready_check(ticket["ready_id"], user_id_str)
        return {"detail": "Successfully removed from matchmaking queue"}

    cancelled = await queue_store.cancel_queue(
        user_id_str, payload.time_control_seconds
    )

    if not cancelled:
        raise EntityNotFoundException("Active matchmaking queue ticket not found")

    return {"detail": "Successfully removed from matchmaking queue"}


@router.get(
    "/overview",
    response_model=MatchmakingOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Players online and the usual wait in each mode",
)
async def get_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    """For the play page: how many players are online and how long a match
    usually takes to find in each mode."""
    online = await db.scalar(
        select(func.count()).select_from(User).where(User.is_online.is_(True))
    )
    return MatchmakingOverviewResponse(
        players_online=online or 0,
        typical_wait_seconds={
            mode: await queue_store.typical_wait(mode.value) for mode in MatchMode
        },
    )


@router.get(
    "/status",
    response_model=QueueTicketResponse,
    status_code=status.HTTP_200_OK,
    summary="Poll queue or active match state",
)
async def get_queue_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    user_id_str = user_id_to_string(current_user.id)

    # 1. Check Redis first (user is still waiting in queue)
    ticket = await queue_store.get_user_ticket(user_id_str)
    if ticket:
        return await _ticket_response(queue_store, ticket)

    # 2. Not in Redis -> check MySQL for an ACTIVE or WAITING match
    match_repo = MatchRepository(db)
    active_match = await match_repo.get_active_match_for_user(current_user.id)
    if active_match:
        status_val = (
            QueueStatusEnum.WAITING
            if active_match.status == MatchStatus.WAITING
            else QueueStatusEnum.MATCHED
        )
        return QueueTicketResponse(
            ticket_id=str(uuid.UUID(bytes=active_match.id)),
            user_id=user_id_str,
            time_control_seconds=active_match.time_control_seconds,
            mode=active_match.mode,
            elo=await UserStatsRepository(db).get_rating(current_user.id),
            status=status_val,
            queued_at=active_match.created_at,
            matched_match_id=str(uuid.UUID(bytes=active_match.id)),
        )

    raise EntityNotFoundException("No active matchmaking ticket or match found.")


async def _ticket_response(
    queue_store: MatchmakingQueueStore, ticket: dict
) -> QueueTicketResponse:
    """A ticket, with who has accepted while its ready check is open."""
    response = QueueTicketResponse(**ticket)
    if ticket.get("status") == "FOUND":
        check = await queue_store.get_ready_check(ticket["ready_id"]) or {}
        mine = "a1" if check.get("p1") == ticket["user_id"] else "a2"
        theirs = "a2" if mine == "a1" else "a1"
        response.you_accepted = check.get(mine) == "1"
        response.opponent_accepted = check.get(theirs) == "1"
    return response


@router.post(
    "/ready/accept",
    response_model=QueueTicketResponse,
    status_code=status.HTTP_200_OK,
    summary="Accept the match found for you",
)
async def accept_match(
    current_user: User = Depends(get_current_user),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    """The match starts once both players accept (within a second or so); poll
    GET /matchmaking/status for MATCHED. 404 when there is nothing to accept:
    the time ran out or the other player declined."""
    user_id_str = user_id_to_string(current_user.id)
    if not await queue_store.accept_ready(user_id_str):
        raise EntityNotFoundException("There is no match to accept anymore.")
    ticket = await queue_store.get_user_ticket(user_id_str)
    return await _ticket_response(queue_store, ticket)


@router.post(
    "/ready/decline",
    status_code=status.HTTP_200_OK,
    summary="Decline the match found for you",
)
async def decline_match(
    current_user: User = Depends(get_current_user),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    """You leave the queue (ranked: and can't queue for ranked for a short
    while). Your opponent goes back to the queue if they had accepted."""
    user_id_str = user_id_to_string(current_user.id)
    ticket = await queue_store.get_user_ticket(user_id_str)
    if not ticket or ticket.get("status") != "FOUND":
        raise EntityNotFoundException("There is no match to decline.")
    await queue_store.close_ready_check(ticket["ready_id"], user_id_str)
    return {"detail": "Match declined."}


async def _open_lobby(
    db: AsyncSession,
    queue_store: MatchmakingQueueStore,
    user: User,
    payload: CustomMatchCreateRequest,
):  # type: ignore[no-untyped-def]
    """A WAITING private lobby with a 6-character code, if the user is free."""
    match_repo = MatchRepository(db)
    if await queue_store.is_waiting_in_queue(user_id_to_string(user.id)):
        raise BadRequestException("Please leave the matchmaking queue first.")
    if await match_repo.get_active_match_for_user(user.id):
        raise BadRequestException(
            "Cannot create a match while in an active or pending match"
        )
    return await match_repo.create_custom_match(
        creator_id_bytes=user.id,
        time_control_seconds=payload.time_control_seconds,
        mode=payload.mode,
    )


def _lobby_response(match, creator: User) -> CustomMatchResponse:  # type: ignore[no-untyped-def]
    return CustomMatchResponse(
        id=user_id_to_string(match.id),
        invite_code=match.invite_code,
        status=MatchStatusEnum.WAITING,
        time_control_seconds=match.time_control_seconds,
        mode=match.mode,
        is_private=match.invite_code is not None,
        creator=MatchPlayerResponse(
            id=user_id_to_string(creator.id),
            username=creator.username,
            avatar_url=creator.avatar_url,
        ),
        created_at=match.created_at,
    )


@router.post(
    "/matches/custom",
    response_model=CustomMatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a private custom lobby",
)
async def create_private_match_lobby(
    payload: CustomMatchCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    """
    Creates a pending match lobby in WAITING status with a private 6-character join code.
    """
    match = await _open_lobby(db, queue_store, current_user, payload)
    return _lobby_response(match, current_user)


@router.post(
    "/challenges",
    response_model=CustomMatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Challenge a friend, or a player you've dueled, to a private duel",
)
async def challenge_player(
    payload: ChallengeRequest,
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    """A private lobby, like /matches/custom, plus a MATCH_CHALLENGE
    notification to that player with its code; they accept by joining it.
    Also how a rematch starts. Casual only, like every private duel."""
    opponent = await UserRepository(db).get_by_id(parse_user_id(payload.user_id))
    if opponent is None or opponent.id == current_user.id:
        raise EntityNotFoundException("Player not found")
    link = await FriendshipRepository(db).get_by_users(current_user.id, opponent.id)
    if link is not None and link.status == FriendshipStatus.BLOCKED:
        raise EntityNotFoundException("Player not found")  # as on profiles
    played = await db.scalar(
        select(Match.id)
        .where(
            Match.status == MatchStatus.FINISHED,
            or_(
                and_(
                    Match.player1_id == current_user.id,
                    Match.player2_id == opponent.id,
                ),
                and_(
                    Match.player1_id == opponent.id,
                    Match.player2_id == current_user.id,
                ),
            ),
        )
        .limit(1)
    )
    friends = link is not None and link.status == FriendshipStatus.ACCEPTED
    if not friends and played is None:
        raise ForbiddenException(
            "You can only challenge friends and players you've dueled."
        )

    match = await _open_lobby(db, queue_store, current_user, payload)
    note = Notification(
        user_id=opponent.id,
        kind=NotificationKind.MATCH_CHALLENGE,
        actor_id=current_user.id,
        match_id=match.id,
    )
    db.add(note)
    await db.flush()
    # runs after the response, so after the commit: the lobby exists
    background.add_task(
        notify_challenge,
        note.id,
        player(current_user),
        opponent.id,
        {
            "match_id": user_id_to_string(match.id),
            "invite_code": match.invite_code,
            "time_control_seconds": match.time_control_seconds,
            "mode": match.mode.value,
        },
    )
    return _lobby_response(match, current_user)


@router.post(
    "/challenges/{match_id}/decline",
    status_code=status.HTTP_200_OK,
    summary="Decline a challenge: its lobby closes and the challenger is told",
)
async def decline_challenge(
    match_id: str,
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Only the challenged player can decline. The lobby is closed (ABANDONED),
    so the challenger's lobby page goes back to Play, where a
    CHALLENGE_DECLINED notification says who declined."""
    try:
        match_bytes = user_id_to_bytes(match_id)
    except ValueError:
        raise BadRequestException("Invalid match UUID format")

    challenge = await db.scalar(
        select(Notification).where(
            Notification.user_id == current_user.id,
            Notification.kind == NotificationKind.MATCH_CHALLENGE,
            Notification.match_id == match_bytes,
        )
    )
    if challenge is None:
        raise EntityNotFoundException("Challenge not found")
    match = await MatchRepository(db).get_match_by_id(match_bytes)
    if match is None or match.status != MatchStatus.WAITING:
        raise BadRequestException("This challenge is no longer open.")

    match.status = MatchStatus.ABANDONED
    challenge.is_read = True
    note = Notification(
        user_id=match.player1_id,
        kind=NotificationKind.CHALLENGE_DECLINED,
        actor_id=current_user.id,
        match_id=match.id,
    )
    db.add(note)
    await db.flush()
    background.add_task(
        notify_challenge_declined,
        note.id,
        player(current_user),
        match.player1_id,
        user_id_to_string(match.id),
    )
    return {"detail": "Challenge declined"}


@router.post(
    "/matches/join",
    response_model=CustomMatchResponse,
    status_code=status.HTTP_200_OK,
    summary="Join a custom match lobby using an invite code",
)
async def join_custom_match(
    payload: JoinMatchRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    """
    Validates an invite code, assigns the joining user as player 2, and starts the match.
    """
    match_repo = MatchRepository(db)
    if await queue_store.is_waiting_in_queue(user_id_to_string(current_user.id)):
        raise BadRequestException("Please leave the matchmaking queue first.")
    # 1. Ensure joining player isn't already in an active match
    active_match = await match_repo.get_active_match_for_user(current_user.id)
    if active_match:
        raise BadRequestException(
            "Cannot join a match while in an active or pending match"
        )

    # 2. Join and activate match
    match = await match_repo.join_match_by_code(
        joiner_id_bytes=current_user.id,
        invite_code=payload.invite_code,
    )

    user_repo = UserRepository(db)
    creator_user = await user_repo.get_by_id(match.player1_id)
    username = creator_user.username if creator_user else "Creator"

    return CustomMatchResponse(
        id=user_id_to_string(match.id),
        invite_code=match.invite_code,
        status=MatchStatusEnum(match.status.value),
        time_control_seconds=match.time_control_seconds,
        mode=match.mode,
        is_private=match.invite_code is not None,
        creator=MatchPlayerResponse(
            id=user_id_to_string(match.player1_id),
            username=username,
            avatar_url=None,
        ),
        created_at=match.created_at,
    )


@router.get(
    "/matches/{match_id}",
    response_model=MatchDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve match details by match ID",
)
async def get_match_details(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """
    Fetches match metadata, participants, final HP, scores, and completion info by match UUID.
    """
    try:
        match_bytes = user_id_to_bytes(match_id)
    except ValueError:
        raise BadRequestException("Invalid match UUID format")

    match_repo = MatchRepository(db)
    user_repo = UserRepository(db)

    match = await match_repo.get_match_by_id(match_bytes)
    if not match:
        raise EntityNotFoundException("Match not found")

    # 1. Fetch Player 1
    p1 = await user_repo.get_by_id(match.player1_id)
    player1_resp = MatchPlayerResponse(
        id=user_id_to_string(match.player1_id),
        username=p1.username if p1 else "Unknown Player",
        avatar_url=getattr(p1, "avatar_url", None) if p1 else None,
    )

    player2_resp: MatchPlayerResponse | None = None
    if match.player2_id:
        p2 = await user_repo.get_by_id(match.player2_id)
        player2_resp = MatchPlayerResponse(
            id=user_id_to_string(match.player2_id),
            username=p2.username if p2 else "Unknown Player",
            avatar_url=getattr(p2, "avatar_url", None) if p2 else None,
        )

    return MatchDetailResponse(
        id=user_id_to_string(match.id),
        # The code lets anyone join a private lobby, so only its creator sees it.
        invite_code=match.invite_code if match.player1_id == current_user.id else None,
        status=MatchStatusEnum(match.status.value),
        time_control_seconds=match.time_control_seconds,
        mode=match.mode,
        player1=player1_resp,
        player2=player2_resp,
        winner_id=user_id_to_string(match.winner_id) if match.winner_id else None,
        end_reason=match.end_reason,
        player1_final_hp=match.player1_final_hp,
        player2_final_hp=match.player2_final_hp,
        player1_elo_before=match.player1_elo_before,
        player1_elo_after=match.player1_elo_after,
        player2_elo_before=match.player2_elo_before,
        player2_elo_after=match.player2_elo_after,
        total_turns=match.total_turns or 0,
        duration_seconds=match.duration_seconds or 0,
        started_at=match.started_at,
        ended_at=match.ended_at,
        created_at=match.created_at,
    )


@router.get(
    "/matches/{match_id}/casts",
    response_model=list[MatchCastResponse],
    status_code=status.HTTP_200_OK,
    summary="Audit log of all turns cast in a match",
)
async def get_match_casts(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """
    Fetches the turn-by-turn audit log for a match including words played, glyphs, perks, and damage values.
    """
    try:
        match_bytes = user_id_to_bytes(match_id)
    except ValueError:
        raise BadRequestException("Invalid match UUID format")

    match_repo = MatchRepository(db)
    match = await match_repo.get_match_by_id(match_bytes)

    if not match:
        raise EntityNotFoundException("Match not found")

    # Ensure user was either a participant or match is completed/public
    user_bytes = current_user.id
    if (
        match.player1_id != user_bytes
        and match.player2_id != user_bytes
        and match.status == MatchStatus.ACTIVE
    ):
        raise ForbiddenException(
            "Cannot inspect turn logs of an ongoing match you are not participating in"
        )

    casts = await match_repo.get_casts_for_match(match_bytes)

    return [
        MatchCastResponse(
            id=str(cast.id),
            match_id=match_id,
            turn_number=cast.turn_number,
            player_id=user_id_to_string(cast.player_id),
            word_played=cast.word_played,
            glyphs_payload=cast.glyphs_payload or {},
            status_effects_applied=cast.status_effects_applied,
            damage_dealt=cast.damage_dealt,
            defense_gained=cast.defense_gained,
            heal_amount=cast.heal_amount,
            created_at=cast.created_at,
        )
        for cast in casts
    ]


@router.get(
    "/matches/{match_id}/result",
    response_model=MatchResultResponse,
    status_code=status.HTTP_200_OK,
    summary="A finished match's result, for one of its players",
)
async def get_match_result(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Outcome, Elo, XP and level, achievements moved forward, the word of the
    duel and each side's numbers. Only the match's two players can read it: it
    holds their own progress."""
    try:
        match_bytes = user_id_to_bytes(match_id)
    except ValueError:
        raise BadRequestException("Invalid match UUID format")

    match = await MatchRepository(db).get_match_by_id(match_bytes)
    if match is None or current_user.id not in (match.player1_id, match.player2_id):
        raise EntityNotFoundException("Match not found")
    if match.status != MatchStatus.FINISHED:
        raise BadRequestException("This match has no result: it isn't finished")
    return await _result(db, match, current_user.id)


async def _result(db: AsyncSession, match: Match, me: bytes) -> MatchResultResponse:
    """Build the result screen's data from the match row, its casts and each
    player's saved match_results row."""
    seat = 0 if match.player1_id == me else 1
    ids = (match.player1_id, match.player2_id)
    users = UserRepository(db)
    players = [await users.get_by_id(i) for i in ids]
    saved = {
        row.user_id: row
        for row in await db.scalars(
            select(MatchResult).where(MatchResult.match_id == match.id)
        )
    }
    casts = await MatchRepository(db).get_casts_for_match(match.id)

    def side(i: int) -> ResultSideResponse:
        user, mine = players[i], [c for c in casts if c.player_id == ids[i]]
        row = saved.get(ids[i])
        return ResultSideResponse(
            player=MatchPlayerResponse(
                id=user_id_to_string(ids[i]),
                username=user.username if user else "Unknown Player",
                avatar_url=user.avatar_url if user else None,
            ),
            final_hp=(match.player1_final_hp, match.player2_final_hp)[i],
            elo_before=(match.player1_elo_before, match.player2_elo_before)[i],
            elo_after=(match.player1_elo_after, match.player2_elo_after)[i],
            words_cast=len(mine),
            damage_dealt=sum(c.damage_dealt for c in mine),
            time_left_seconds=row.time_left_seconds if row else None,
            perks_used=row.perks_used if row else None,
        )

    # the word of the duel: the highest score by either player, the earlier on a tie
    best = None
    for cast in casts:
        score = attack_of(saved_glyphs(cast.glyphs_payload))
        if score > 0 and (best is None or score > best[0]):
            best = (score, cast)
    word = None
    if best is not None:
        score, cast = best
        stats = await UserStatsRepository(db).get_by_id(me)
        word = WordOfTheDuelResponse(
            word=cast.word_played,
            score=score,
            turn_number=cast.turn_number,
            player_id=user_id_to_string(cast.player_id),
            personal_best=cast.player_id == me
            and stats is not None
            and stats.highest_scoring_word == cast.word_played
            and stats.highest_word_score == score,
        )

    progress, achievements = None, []
    row = saved.get(me)
    if row is not None:
        level_after, into = level_progress(row.xp_after)
        progress = LevelProgressResponse(
            xp_gained=row.xp_after - row.xp_before,
            xp_before=row.xp_before,
            xp_after=row.xp_after,
            level_before=level_progress(row.xp_before)[0],
            level_after=level_after,
            xp_into_level=into,
            xp_for_next_level=xp_to_next(level_after),
        )
        known = {a.id: a for a in ACHIEVEMENTS}
        for moved in row.achievements:
            a = known.get(moved["id"])
            if a is None:  # removed from the list since
                continue
            achievements.append(
                AchievementProgressResponse(
                    id=a.id,
                    name=a.name,
                    description=a.description,
                    xp_reward=a.xp_reward,
                    reward_perk_id=a.reward_perk_id,
                    target_value=a.target_value,
                    progress_before=moved["before"],
                    progress_after=moved["after"],
                    completed=moved["after"] >= a.target_value,
                )
            )

    return MatchResultResponse(
        match_id=user_id_to_string(match.id),
        end_reason=match.end_reason.value if match.end_reason else None,
        winner_id=user_id_to_string(match.winner_id) if match.winner_id else None,
        you_won=match.winner_id == me,
        total_turns=match.total_turns or 0,
        duration_seconds=match.duration_seconds or 0,
        time_control_seconds=match.time_control_seconds,
        mode=match.mode,
        you=side(seat),
        opponent=side(1 - seat),
        word_of_the_duel=word,
        progress=progress,
        achievements=achievements,
    )


@router.delete(
    "/matches/{match_id}",
    status_code=status.HTTP_200_OK,
    summary="Cancel a custom match lobby",
)
async def cancel_custom_match(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """
    Cancels a pending WAITING match lobby. Unlocks the host so they can queue or host again.
    """
    try:
        match_bytes = user_id_to_bytes(match_id)
    except ValueError:
        raise BadRequestException("Invalid match UUID format.")

    match_repo = MatchRepository(db)
    await match_repo.cancel_custom_match(
        match_id_bytes=match_bytes,
        user_id_bytes=current_user.id,
    )

    return {"detail": "Match lobby cancelled successfully"}


@router.delete(
    "/matches/{match_id}/abandon",
    status_code=status.HTTP_200_OK,
    summary="Abandon an active match",
)
async def abandon_active_match(
    match_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db, scope="function"),
    queue_store: MatchmakingQueueStore = Depends(get_matchmaking_queue),
):
    """
    Abandons an active match. Marks the match as ABANDONED and unlocks the user.
    """
    try:
        match_bytes = user_id_to_bytes(match_id)
    except ValueError:
        raise BadRequestException("Invalid match UUID format.")

    # A game being played over the socket ends as a resignation, so the
    # opponent is told and the result is saved.
    live_id = str(uuid.UUID(bytes=match_bytes))
    if await resign_live(request.app, live_id, user_id_to_string(current_user.id)):
        return {"detail": "Active match abandoned successfully"}

    match_repo = MatchRepository(db)
    match = await match_repo.abandon_active_match(
        match_id_bytes=match_bytes,
        user_id_bytes=current_user.id,
    )
    # Commit before clearing tickets, so a status poll never sees neither.
    await db.commit()

    # Both players' MATCHED tickets point at this match; drop them so the
    # players can queue or host again immediately.
    for player_id in (match.player1_id, match.player2_id):
        if player_id:
            await queue_store.clear_matched_ticket(user_id_to_string(player_id))

    return {"detail": "Active match abandoned successfully"}
