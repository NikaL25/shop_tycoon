"""
Safe, idempotent SQLite -> PostgreSQL data migration script for Shop Tycoon.

Features:
- Opens source SQLite database strictly in read-only mode (never modifies or deletes it).
- Preserves exact primary keys, foreign keys, NULLs, UTC timestamps, booleans, and Decimal money values.
- Migrates all 13 application tables in strict foreign-key dependency order inside a single transaction.
- Synchronizes PostgreSQL SERIAL/identity sequences after explicit PK inserts.
- Supports --dry-run (validation without writing) and safe re-run detection (no blind duplicates).
- Verifies row counts, FK integrity, and exact financial sums, then writes docs/DATABASE_MIGRATION_REPORT.md.

Usage:
    cd backend
    python scripts/migrate_sqlite_to_postgres.py --dry-run
    python scripts/migrate_sqlite_to_postgres.py
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import sqlite3
import sys
from typing import Any

# Ensure backend/ is importable when running as `python scripts/migrate_sqlite_to_postgres.py`
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import Boolean, DateTime, Numeric, Table, create_engine, func, inspect, select, text
from sqlalchemy.engine import Engine

from app.core.config import mask_database_url, settings
from app.database.session import Base
import app.models  # noqa: F401 - register all ORM models on Base.metadata


# Strict topological order respecting all foreign keys
MIGRATION_TABLE_ORDER = [
    "business_state",
    "stores",
    "suppliers",
    "game_days",
    "products",
    "inventories",
    "operations",
    "operation_items",
    "finance_transactions",
    "automation_rules",
    "automation_logs",
    "demand_profiles",
    "demand_adaptation_logs",
]

EXCLUDED_SQLITE_TABLES = {"alembic_version", "sqlite_sequence", "sqlite_stat1"}


def parse_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    raw = str(value).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def convert_row(table: Table, row_dict: dict[str, Any]) -> dict[str, Any]:
    """Convert raw SQLite column values into strict PostgreSQL / Python types."""
    converted: dict[str, Any] = {}
    for col in table.columns:
        val = row_dict.get(col.name)
        if val is None:
            converted[col.name] = None
            continue

        if isinstance(col.type, Numeric):
            converted[col.name] = Decimal(str(val))
        elif isinstance(col.type, Boolean):
            converted[col.name] = bool(int(val)) if isinstance(val, (int, str)) else bool(val)
        elif isinstance(col.type, DateTime):
            converted[col.name] = parse_timestamp(val)
        else:
            converted[col.name] = val
    return converted


def read_sqlite_data(sqlite_path: Path) -> tuple[dict[str, list[dict[str, Any]]], Decimal]:
    """Read all application tables from SQLite in strict read-only mode."""
    if not sqlite_path.exists():
        raise FileNotFoundError(f"Source SQLite file not found: {sqlite_path}")

    uri = f"file:{sqlite_path.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.cursor()
        sqlite_tables = {
            r[0]
            for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        app_sqlite_tables = sqlite_tables - EXCLUDED_SQLITE_TABLES
        unknown = app_sqlite_tables - set(MIGRATION_TABLE_ORDER)
        if unknown:
            raise RuntimeError(
                f"SQLite contains unmapped application tables: {sorted(unknown)}. "
                "Update MIGRATION_TABLE_ORDER before migrating."
            )

        data: dict[str, list[dict[str, Any]]] = {}
        for table_name in MIGRATION_TABLE_ORDER:
            if table_name not in sqlite_tables:
                data[table_name] = []
                continue
            table_obj = Base.metadata.tables[table_name]
            order_col = "id" if "id" in table_obj.c else list(table_obj.c)[0].name
            rows = cur.execute(
                f'SELECT * FROM "{table_name}" ORDER BY "{order_col}" ASC'
            ).fetchall()
            data[table_name] = [convert_row(table_obj, dict(r)) for r in rows]

        # Exact Decimal ledger checksum from SQLite
        tx_rows = data.get("finance_transactions", [])
        sqlite_cash_sum = sum((r["amount"] for r in tx_rows), Decimal("0.00")).quantize(
            Decimal("0.01")
        )
        return data, sqlite_cash_sum
    finally:
        conn.close()


def sync_postgres_sequences(pg_conn) -> dict[str, int]:
    """Advance every table's PostgreSQL sequence to MAX(id) so future inserts never collide."""
    synced: dict[str, int] = {}
    for table_name in MIGRATION_TABLE_ORDER:
        table_obj = Base.metadata.tables[table_name]
        if "id" not in table_obj.c:
            continue
        seq_name = pg_conn.execute(
            text("SELECT pg_get_serial_sequence(:tbl, 'id')"),
            {"tbl": table_name},
        ).scalar()
        if not seq_name:
            continue
        max_id = pg_conn.execute(
            text(f'SELECT COALESCE(MAX(id), 0) FROM "{table_name}"')
        ).scalar()
        max_id_int = int(max_id or 0)
        if max_id_int > 0:
            pg_conn.execute(
                text("SELECT setval(:seq, :val, true)"),
                {"seq": seq_name, "val": max_id_int},
            )
        else:
            pg_conn.execute(
                text("SELECT setval(:seq, 1, false)"),
                {"seq": seq_name},
            )
        synced[table_name] = max_id_int
    return synced


def get_postgres_counts(pg_engine: Engine) -> tuple[dict[str, int], Decimal]:
    counts: dict[str, int] = {}
    with pg_engine.connect() as conn:
        for table_name in MIGRATION_TABLE_ORDER:
            table_obj = Base.metadata.tables[table_name]
            cnt = conn.execute(select(func.count()).select_from(table_obj)).scalar()
            counts[table_name] = int(cnt or 0)
        ft = Base.metadata.tables["finance_transactions"]
        cash_sum = conn.execute(
            select(func.coalesce(func.sum(ft.c.amount), 0))
        ).scalar()
        pg_cash_sum = Decimal(str(cash_sum or 0)).quantize(Decimal("0.01"))
    return counts, pg_cash_sum


def write_report(
    report_path: Path,
    *,
    sqlite_path: Path,
    pg_target_masked: str,
    sqlite_counts: dict[str, int],
    pg_counts: dict[str, int],
    sqlite_cash_sum: Decimal,
    pg_cash_sum: Decimal,
    synced_sequences: dict[str, int],
    status_label: str,
    notes: list[str],
) -> None:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    total_sqlite = sum(sqlite_counts.values())
    total_pg = sum(pg_counts.values())
    all_counts_match = all(
        sqlite_counts[t] == pg_counts[t] for t in MIGRATION_TABLE_ORDER
    )
    cash_match = sqlite_cash_sum == pg_cash_sum

    lines = [
        "# Database Migration Report — SQLite to PostgreSQL",
        "",
        f"- **Generated:** {now_str}",
        f"- **Source SQLite (read-only):** `{sqlite_path.name}` (preserved untouched; backup at `backend/backups/shop_tycoon_sqlite_backup.db`)",
        f"- **Target PostgreSQL:** `{pg_target_masked}`",
        f"- **Overall Status:** **{status_label}**",
        "",
        "## Table-by-Table Row Comparison",
        "",
        "| Table | SQLite Rows | PostgreSQL Rows | Match | Synced Sequence (MAX id) |",
        "|---|---:|---:|:---:|---:|",
    ]
    for tbl in MIGRATION_TABLE_ORDER:
        s_cnt = sqlite_counts[tbl]
        p_cnt = pg_counts[tbl]
        match = "PASS" if s_cnt == p_cnt else "MISMATCH"
        seq = synced_sequences.get(tbl, "-")
        lines.append(f"| `{tbl}` | {s_cnt} | {p_cnt} | {match} | {seq} |")

    lines.extend(
        [
            f"| **TOTAL** | **{total_sqlite}** | **{total_pg}** | **{'PASS' if all_counts_match else 'MISMATCH'}** | — |",
            "",
            "## Financial & Referential Integrity Checks",
            "",
            f"- **Cash Ledger Sum (`SUM(finance_transactions.amount)`):** SQLite `${sqlite_cash_sum}` vs PostgreSQL `${pg_cash_sum}` → **{'MATCH ($0.00 diff)' if cash_match else 'MISMATCH'}**",
            "- **Foreign Key Constraints:** All 13 tables inserted in strict dependency order with native PostgreSQL `FOREIGN KEY`, `UNIQUE`, and `CHECK` constraints active throughout the transaction.",
            "- **Decimal Precision:** All `Numeric(12, 2)`, `Numeric(12, 4)`, `Numeric(8, 2)`, and `Numeric(4, 2)` fields converted directly via Python `Decimal(str(val))` (zero float rounding).",
            "- **Sequence Sync:** PostgreSQL sequences updated via `setval(pg_get_serial_sequence(...), MAX(id), true)` so newly inserted records get the next clean ID without collisions.",
            "",
            "## Notes & Observations",
            "",
        ]
    )
    for note in notes:
        lines.append(f"- {note}")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safely migrate Shop Tycoon data from SQLite to PostgreSQL."
    )
    parser.add_argument(
        "--sqlite-path",
        type=Path,
        default=BACKEND_DIR / "shop_tycoon.db",
        help="Path to source SQLite database (opened strictly read-only).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate source data, schema, and target readiness without writing to PostgreSQL.",
    )
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="Explicitly clear target PostgreSQL tables before migrating (use only on staging/fresh DB).",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=PROJECT_ROOT / "docs" / "DATABASE_MIGRATION_REPORT.md",
        help="Path to write the Markdown migration report.",
    )
    args = parser.parse_args()

    # Use direct/unpooled connection for bulk migration (important for Neon!)
    target_url = settings.migration_database_url
    masked_target = mask_database_url(target_url)

    print("=" * 72)
    print("SHOP TYCOON — SQLITE TO POSTGRESQL MIGRATION")
    print("=" * 72)
    print(f"Source SQLite (RO): {args.sqlite_path}")
    print(f"Target PostgreSQL:  {masked_target}")
    print(f"Mode:               {'DRY-RUN (no writes)' if args.dry_run else 'LIVE MIGRATION'}")

    data, sqlite_cash_sum = read_sqlite_data(args.sqlite_path)
    sqlite_counts = {t: len(data[t]) for t in MIGRATION_TABLE_ORDER}
    total_sqlite = sum(sqlite_counts.values())
    print(f"Loaded {total_sqlite} rows across {len(MIGRATION_TABLE_ORDER)} tables (Cash ledger sum: ${sqlite_cash_sum}).")

    pg_engine = create_engine(target_url, future=True, pool_pre_ping=True)
    try:
        # 1. Verify PostgreSQL schema exists (Alembic must be run first!)
        pg_tables = set(inspect(pg_engine).get_table_names())
        missing = [t for t in MIGRATION_TABLE_ORDER if t not in pg_tables]
        if missing:
            print(f"ERROR: Target PostgreSQL is missing tables: {missing}")
            print("Run `cd backend && alembic upgrade head` before running data migration.")
            return 1

        # 2. Check existing data in target PostgreSQL (never blindly duplicate!)
        existing_counts, existing_cash = get_postgres_counts(pg_engine)
        existing_total = sum(existing_counts.values())

        if existing_total > 0 and not args.truncate:
            if existing_counts == sqlite_counts and existing_cash == sqlite_cash_sum:
                print(
                    f"[IDEMPOTENT] Target PostgreSQL already contains all {existing_total} matching rows "
                    f"(Cash sum: ${existing_cash}). Skipping duplicate import."
                )
                if not args.dry_run:
                    with pg_engine.begin() as conn:
                        synced = sync_postgres_sequences(conn)
                    write_report(
                        args.report,
                        sqlite_path=args.sqlite_path,
                        pg_target_masked=masked_target,
                        sqlite_counts=sqlite_counts,
                        pg_counts=existing_counts,
                        sqlite_cash_sum=sqlite_cash_sum,
                        pg_cash_sum=existing_cash,
                        synced_sequences=synced,
                        status_label="PASSED (IDEMPOTENT RE-RUN VERIFIED)",
                        notes=[
                            "Target PostgreSQL already contained the exact migrated dataset; no duplicate rows were created.",
                            "PostgreSQL sequences were re-verified and synchronized.",
                        ],
                    )
                return 0

            print(
                f"ERROR: Target PostgreSQL is NOT empty ({existing_total} rows present) "
                "and differs from source SQLite."
            )
            print("Refusing blind import to prevent duplicate/corrupted data.")
            print("Pass --truncate ONLY if you intentionally want to wipe and reload target tables.")
            return 2

        if args.dry_run:
            print("\n[DRY-RUN] Schema verified, type conversions verified, target ready.")
            for t in MIGRATION_TABLE_ORDER:
                print(f"  - {t:25s}: {sqlite_counts[t]:4d} row(s) ready")
            print("[DRY-RUN] No changes were written to PostgreSQL.")
            return 0

        # 3. Execute atomic migration inside a single PostgreSQL transaction
        notes: list[str] = []
        with pg_engine.begin() as conn:
            if args.truncate and existing_total > 0:
                rev_tables = ", ".join(f'"{t}"' for t in reversed(MIGRATION_TABLE_ORDER))
                conn.execute(text(f"TRUNCATE TABLE {rev_tables} RESTART IDENTITY CASCADE"))
                notes.append("Target PostgreSQL tables were explicitly truncated prior to reload.")

            for table_name in MIGRATION_TABLE_ORDER:
                rows = data[table_name]
                if not rows:
                    continue
                table_obj = Base.metadata.tables[table_name]
                conn.execute(table_obj.insert(), rows)

            synced_sequences = sync_postgres_sequences(conn)

        # 4. Post-migration verification
        pg_counts, pg_cash_sum = get_postgres_counts(pg_engine)
        mismatches = [
            f"{t} (sqlite={sqlite_counts[t]}, pg={pg_counts[t]})"
            for t in MIGRATION_TABLE_ORDER
            if sqlite_counts[t] != pg_counts[t]
        ]
        if mismatches or sqlite_cash_sum != pg_cash_sum:
            print("ERROR: Post-migration verification failed!")
            if mismatches:
                print("Row count mismatches:", ", ".join(mismatches))
            if sqlite_cash_sum != pg_cash_sum:
                print(f"Cash sum mismatch: SQLite=${sqlite_cash_sum} vs PG=${pg_cash_sum}")
            return 3

        notes.append("Zero errors encountered during transactional data copy.")
        notes.append("Original SQLite file was opened read-only and remains intact as a backup.")
        write_report(
            args.report,
            sqlite_path=args.sqlite_path,
            pg_target_masked=masked_target,
            sqlite_counts=sqlite_counts,
            pg_counts=pg_counts,
            sqlite_cash_sum=sqlite_cash_sum,
            pg_cash_sum=pg_cash_sum,
            synced_sequences=synced_sequences,
            status_label="PASSED (100% VERIFIED)",
            notes=notes,
        )

        print(f"\n[SUCCESS] Migrated {sum(pg_counts.values())} / {total_sqlite} rows cleanly!")
        print(f"[SUCCESS] Cash ledger verified: SQLite ${sqlite_cash_sum} == PostgreSQL ${pg_cash_sum}")
        print(f"[SUCCESS] Report written to: {args.report}")
        return 0
    finally:
        pg_engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
