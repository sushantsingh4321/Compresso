"""Grant or revoke administrator rights: python -m scripts.set_admin EMAIL [--revoke].

Uses COMPRESSO_DATABASE_URL like the API. The change is written to the audit log with
no actor (it came from the command line).
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import select

from app.core.config import Settings
from app.core.db import Database
from app.models import User
from app.modules.admin.service import record


async def run(email: str, revoke: bool, settings: Settings) -> int:
    db = Database(settings.database_url)
    try:
        async with db.sessionmaker() as session:
            user = await session.scalar(select(User).where(User.email == email.strip().lower()))
            if user is None:
                print(f"No account with email {email}", file=sys.stderr)
                return 1
            if user.is_admin == (not revoke):
                print(f"{user.email} is already {'not ' if revoke else ''}an administrator")
                return 0
            user.is_admin = not revoke
            record(
                session, None, "user.admin", "user", str(user.id), {"to": not revoke, "via": "cli"}
            )
            await session.commit()
            print(f"{user.email} is {'no longer ' if revoke else 'now '}an administrator")
            return 0
    finally:
        await db.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("--revoke", action="store_true")
    args = parser.parse_args(argv)
    return asyncio.run(run(args.email, args.revoke, Settings()))


if __name__ == "__main__":
    raise SystemExit(main())
