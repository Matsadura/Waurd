# backend/main.py
import asyncio
import logging

from backend.core.vault import load_vault_secrets #vault
from backend.core.config import settings

# vault - Load secrets before importing the database engine
vault_secrets = load_vault_secrets()

settings.DB_PASSWORD = vault_secrets["DB_USER_PASSWORD"]
settings.GOOGLE_CLIENT_SECRET = vault_secrets["GOOGLE_CLIENT_SECRET"]

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import Depends, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.v1.router import api_v1_router
from backend.ws.records import abandon_unfinished_matches, sync_achievements
from backend.ws.chat_ws import reset_online_status
from backend.ws.chat_ws import router as chat_ws_router
from backend.ws.match_ws import router as match_ws_router

from backend.core.exceptions import AppException
from backend.core.matchmakerworker import MatchmakerWorker
from backend.core.matchmaking_store import MatchmakingQueueStore
from backend.db.session import async_session_maker, engine, get_db

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # 1. Initialize Redis connection pool
    app.state.redis = aioredis.from_url(
        str(settings.REDIS_URL),
        decode_responses=True,
        max_connections=settings.REDIS_POOL_SIZE,
    )
    try:
        await app.state.redis.ping()
    except (aioredis.ConnectionError, aioredis.TimeoutError) as err:
        raise RuntimeError(
            f"Failed to connect to Redis at {settings.REDIS_URL}"
        ) from err
    # Games live in memory, so any match still active was lost by a restart
    await abandon_unfinished_matches(app)
    await reset_online_status()
    await sync_achievements()

    # 2. Launch background matchmaker worker task
    queue_store = MatchmakingQueueStore(app.state.redis)
    worker = MatchmakerWorker(
        queue_store=queue_store,
        session_factory=async_session_maker,
    )
    worker_task = asyncio.create_task(worker.start_loop())

    yield
    # 3. Teardown: cancel worker, close Redis pool, and dispose engine
    worker_task.cancel()
    try:
        await worker_task
    except asyncio.CancelledError:
        pass

    await app.state.redis.aclose()
    await engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    lifespan=lifespan,
)

# Mandatory for HTTP cookies to be sent across browser origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-CSRF-Token"],
)


# Exception Handlers
@app.exception_handler(AppException)
async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
    )


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    error = exc.errors()[0]
    error_type = error.get("type", "")
    context = error.get("ctx", {})
    location = error.get("loc", ())
    field = str(location[-1]) if location else "value"
    field_names = {
        "username": "Username",
        "email": "Email",
        "password": "Password",
        "avatar_url": "Avatar URL",
        "target_user_id": "User ID",
        "user_id": "User ID",
        "request_id": "Request ID",
        "code": "Code",
        "new_password": "Password",
        "token": "Reset token",
        "perk_ids": "Perks",
        "perk_id": "Perk",
    }
    field_name = field_names.get(field, "Value")

    if field == "email" or error_type == "email_parsing":
        detail = "Email must be a valid email address."
    elif error_type in {"string_too_short", "too_short"}:
        if context.get("field_type") == "List":
            detail = (
                f"{field_name} must have at least {context.get('min_length')} items."
            )
        else:
            detail = (
                f"{field_name} must be at least {context.get('min_length')} characters."
            )
    elif error_type in {"string_too_long", "too_long"}:
        if context.get("field_type") == "List":
            detail = (
                f"{field_name} must have at most {context.get('max_length')} items."
            )
        else:
            detail = (
                f"{field_name} must be at most {context.get('max_length')} characters."
            )
    elif error_type == "missing":
        detail = f"{field_name} is required."
    elif error_type in {"uuid_parsing", "uuid_type"}:
        detail = f"{field_name} is invalid."
    elif error_type == "value_error":
        raw_msg = str(error.get("msg", ""))
        if raw_msg.startswith("Value error, "):
            detail = raw_msg.removeprefix("Value error, ").strip()
        elif raw_msg and raw_msg != "Value error":
            detail = raw_msg
        else:
            detail = "Provide a target user ID or username."
    else:
        detail = f"{field_name} is invalid."

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": detail},
    )


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_: Request, exc: IntegrityError) -> JSONResponse:
    conflict = str(exc.orig).lower() if exc.orig else str(exc).lower()
    detail = (
        "Username or email already exists."
        if "username" in conflict or "email" in conflict
        else "Data conflict."
    )
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": detail},
    )


@app.exception_handler(DBAPIError)
async def dbapi_error_handler(_: Request, exc: DBAPIError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal database operation failed."},
    )


# Routers
app.include_router(api_v1_router, prefix=settings.API_V1_STR)
app.include_router(match_ws_router, prefix="/ws")
app.include_router(chat_ws_router, prefix="/ws")


# Health Check with detailed error capture
@app.get("/health", tags=["Monitoring"], status_code=status.HTTP_200_OK)
async def unified_health_check(
    request: Request,
    db: AsyncSession = Depends(get_db, scope="function"),
) -> JSONResponse:
    redis_client = request.app.state.redis
    db_failed = False
    redis_failed = False

    async def check_db() -> bool:
        nonlocal db_failed
        try:
            result = await db.execute(text("SELECT 1"))
            return bool(result.scalar())
        except Exception:
            db_failed = True
            logger.exception("Health check DB failure")
            return False

    async def check_redis() -> bool:
        nonlocal redis_failed
        try:
            return bool(await redis_client.ping())
        except Exception:
            redis_failed = True
            logger.exception("Health check Redis failure")
            return False

    db_ok, redis_ok = await asyncio.gather(check_db(), check_redis())
    healthy = db_ok and redis_ok

    payload = {
        "status": "healthy" if healthy else "degraded",
        "services": {
            "database": {
                "status": "up" if db_ok else "down",
                **({"error": "Database unavailable"} if db_failed else {}),
            },
            "redis": {
                "status": "up" if redis_ok else "down",
                **({"error": "Redis unavailable"} if redis_failed else {}),
            },
        },
    }

    return JSONResponse(
        status_code=status.HTTP_200_OK
        if healthy
        else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload,
    )
