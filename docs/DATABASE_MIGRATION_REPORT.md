# Database Migration Report — SQLite to PostgreSQL

- **Generated:** 2026-12-10 01:44:06 UTC
- **Source SQLite (read-only):** `shop_tycoon.db` (preserved untouched; backup at `backend/backups/shop_tycoon_sqlite_backup.db`)
- **Target PostgreSQL:** `postgresql+psycopg://shop_user:***@localhost:5433/shop_tycoon`
- **Overall Status:** **PASSED (IDEMPOTENT RE-RUN VERIFIED)**

## Table-by-Table Row Comparison

| Table | SQLite Rows | PostgreSQL Rows | Match | Synced Sequence (MAX id) |
|---|---:|---:|:---:|---:|
| `business_state` | 1 | 1 | PASS | 1 |
| `stores` | 1 | 1 | PASS | 1 |
| `suppliers` | 3 | 3 | PASS | 3 |
| `game_days` | 5 | 5 | PASS | 5 |
| `products` | 10 | 10 | PASS | 10 |
| `inventories` | 10 | 10 | PASS | 10 |
| `operations` | 84 | 84 | PASS | 84 |
| `operation_items` | 117 | 117 | PASS | 117 |
| `finance_transactions` | 84 | 84 | PASS | 84 |
| `automation_rules` | 1 | 1 | PASS | 1 |
| `automation_logs` | 1 | 1 | PASS | 1 |
| `demand_profiles` | 10 | 10 | PASS | 10 |
| `demand_adaptation_logs` | 10 | 10 | PASS | 10 |
| **TOTAL** | **337** | **337** | **PASS** | — |

## Financial & Referential Integrity Checks

- **Cash Ledger Sum (`SUM(finance_transactions.amount)`):** SQLite `$1600.30` vs PostgreSQL `$1600.30` → **MATCH ($0.00 diff)**
- **Foreign Key Constraints:** All 13 tables inserted in strict dependency order with native PostgreSQL `FOREIGN KEY`, `UNIQUE`, and `CHECK` constraints active throughout the transaction.
- **Decimal Precision:** All `Numeric(12, 2)`, `Numeric(12, 4)`, `Numeric(8, 2)`, and `Numeric(4, 2)` fields converted directly via Python `Decimal(str(val))` (zero float rounding).
- **Sequence Sync:** PostgreSQL sequences updated via `setval(pg_get_serial_sequence(...), MAX(id), true)` so newly inserted records get the next clean ID without collisions.

## Notes & Observations

- Target PostgreSQL already contained the exact migrated dataset; no duplicate rows were created.
- PostgreSQL sequences were re-verified and synchronized.
