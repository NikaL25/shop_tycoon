"""
Administrative bootstrap script to safely assign legacy pre-auth records (owner_id IS NULL)
to an explicitly chosen existing user account.

Legacy records are NEVER deleted by Alembic migrations and NEVER assigned to a random user.

Usage:
    cd backend
    python scripts/claim_legacy_data.py --email admin@example.com --dry-run
    python scripts/claim_legacy_data.py --email admin@example.com
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func, select, update

from app.database.session import AsyncSessionLocal, dispose_engine
from app.models import BusinessState, GameDay, Store, User


async def run(email: str, dry_run: bool) -> int:
    normalized = email.strip().lower()
    async with AsyncSessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == normalized))
        if user is None:
            print(f"ERROR: User '{normalized}' was not found. Register the account first.")
            return 1

        legacy_stores = int(
            await db.scalar(select(func.count(Store.id)).where(Store.owner_id.is_(None))) or 0
        )
        legacy_days = int(
            await db.scalar(select(func.count(GameDay.id)).where(GameDay.owner_id.is_(None))) or 0
        )
        legacy_states = int(
            await db.scalar(
                select(func.count(BusinessState.id)).where(BusinessState.owner_id.is_(None))
            )
            or 0
        )

        print(f"Target user: #{user.id} ({user.email})")
        print(
            f"Unclaimed legacy records: stores={legacy_stores}, "
            f"game_days={legacy_days}, business_state={legacy_states}"
        )

        if legacy_stores == 0 and legacy_days == 0 and legacy_states == 0:
            print("No legacy pre-auth records remain unclaimed.")
            return 0

        if dry_run:
            print("[DRY-RUN] No changes written.")
            return 0

        user_has_state = await db.scalar(
            select(BusinessState).where(BusinessState.owner_id == user.id)
        )
        user_has_days = int(
            await db.scalar(
                select(func.count(GameDay.id)).where(GameDay.owner_id == user.id)
            )
            or 0
        )
        if user_has_state is not None or user_has_days > 0:
            print(
                "ERROR: Target user already has an initialized business_state or game_days. "
                "Create a clean account or resolve conflicts manually before claiming legacy data."
            )
            return 2

        await db.execute(
            update(Store).where(Store.owner_id.is_(None)).values(owner_id=user.id)
        )
        await db.execute(
            update(GameDay).where(GameDay.owner_id.is_(None)).values(owner_id=user.id)
        )
        await db.execute(
            update(BusinessState)
            .where(BusinessState.owner_id.is_(None))
            .values(owner_id=user.id)
        )
        await db.commit()
        print(f"[SUCCESS] Assigned legacy records safely to {user.email}.")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Assign legacy pre-auth records to a specific user.")
    parser.add_argument("--email", required=True, help="Email of an existing registered user.")
    parser.add_argument("--dry-run", action="store_true", help="Inspect counts without modifying data.")
    args = parser.parse_args()

    async def _runner() -> int:
        try:
            return await run(args.email, args.dry_run)
        finally:
            await dispose_engine()

    return asyncio.run(_runner())


if __name__ == "__main__":
    raise SystemExit(main())
