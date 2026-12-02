"""Create a game master account, or promote it if the email already exists.

uv run python scripts/seed_admin.py
uv run python scripts/seed_admin.py --email gm@example.com --username gm

The password comes from --password, else ADMIN_PASSWORD, else the seed
password below. An existing account keeps its password and only gets the role.
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pydantic import ValidationError
from sqlalchemy import or_, select

from backend.core.security import hash_password
from backend.db.session import async_session_maker, engine
from backend.models import User, UserRole, UserStats
from backend.schemas.user import UserCreateRequest

SEED_PASSWORD = "SecureP@ssw0rd!123"  # same as seed_db.py: local development only


async def seed_admin(username: str, email: str, password: str) -> int:
    try:  # the same rules as signing up
        account = UserCreateRequest(username=username, email=email, password=password)
    except ValidationError as error:
        for issue in error.errors():
            print(f"{issue['loc'][0]}: {issue['msg']}", file=sys.stderr)
        return 1

    async with async_session_maker() as session:
        user = await session.scalar(
            select(User).where(
                or_(User.email == account.email, User.username == account.username)
            )
        )
        if user is not None and user.email != account.email:
            print(
                f"Username {account.username} is taken by {user.email}", file=sys.stderr
            )
            return 1
        if user is not None:
            user.role = UserRole.GAME_MASTER
            await session.commit()
            print(f"{user.username} ({user.email}) already exists; now GAME_MASTER")
        else:
            session.add(
                User(
                    username=account.username,
                    email=account.email,
                    password_hash=hash_password(account.password),
                    role=UserRole.GAME_MASTER,
                    stats=UserStats(),
                )
            )
            await session.commit()
            print(f"Created game master {account.username} ({account.email})")
    await engine.dispose()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--username", default="admin")
    parser.add_argument("--email", default="admin@email.com")
    parser.add_argument(
        "--password", default=os.environ.get("ADMIN_PASSWORD", SEED_PASSWORD)
    )
    args = parser.parse_args()
    raise SystemExit(asyncio.run(seed_admin(args.username, args.email, args.password)))


if __name__ == "__main__":
    main()
