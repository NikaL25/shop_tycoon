# Refactoring Plan — Classic Vite Frontend + PostgreSQL (Docker & Neon) Migration

## 1. Current State Audit

### Frontend Audit (`frontend/`)
- **Entry point:** `index.html` loads `/src/main.tsx`.
- **Current file structure:**
  - `src/main.tsx` mounts `<App />` from `./app/App`.
  - `src/app/App.tsx` contains both global providers (`QueryClientProvider`, `ToastProvider`) AND the entire layout shell (sidebar, mobile drawer, top header, store switcher, page switching).
  - `src/components/` mixes 4 distinct concerns in one flat folder:
    - `format.ts` (formatting utilities — belongs in `src/utils/`)
    - `ui.tsx` (generic UI primitives — belongs in `src/components/ui/`)
    - `ToastProvider.tsx` (global notification context/UI — belongs in `src/components/common/`)
    - `StoreWorldCanvas.tsx` (domain interactive isometric SVG store — belongs in `src/components/store/`)
  - `tsconfig.json` is a single config without Vite's classic `tsconfig.app.json` + `tsconfig.node.json` split.
  - `src/services/api.ts` hardcodes `API_BASE = '/api/v1'` (relies solely on Vite dev proxy without an optional `VITE_API_BASE_URL` env override).
- **Dependencies:** React 18, TypeScript 5.7, Vite 6.4, Tailwind CSS 4, TanStack Query 5, Recharts 2.15, Lucide React.

### Backend Audit (`backend/`)
- **Database engine:** SQLite (`backend/shop_tycoon.db`) hardcoded as fallback in `app/core/config.py` and `alembic.ini`.
- **SQLite-specific code locations:**
  1. `backend/app/core/config.py`: `database_url` defaults to `sqlite:///.../shop_tycoon.db`; no `APP_ENV`, `DEBUG`, or `DATABASE_URL_UNPOOLED`.
  2. `backend/app/database/session.py`: `check_same_thread=False`, `PRAGMA foreign_keys=ON` listener, no strict PostgreSQL requirement, no `pool_pre_ping=True`, no Neon SSL handling.
  3. `backend/app/main.py`: calls `Base.metadata.create_all(bind=engine)` on startup instead of relying strictly on Alembic migrations.
  4. `backend/alembic.ini` & `backend/alembic/env.py`: `sqlalchemy.url` defaults to SQLite; `env.py` does not prefer `DATABASE_URL_UNPOOLED` for Neon direct migrations.
  5. `backend/tests/conftest.py`: creates isolated SQLite `tmp_path` files per test instead of testing directly against PostgreSQL.
- **ORM models (`backend/app/models/entities.py`):** 13 normalized SQLAlchemy 2.x tables (`business_state`, `stores`, `suppliers`, `products`, `inventories`, `game_days`, `operations`, `operation_items`, `finance_transactions`, `automation_rules`, `automation_logs`, `demand_profiles`, `demand_adaptation_logs`) using `Numeric(12, 2)`/`Numeric(12, 4)`, `DateTime(timezone=True)`, `Boolean`, `ForeignKey`, `CheckConstraint`, `UniqueConstraint`, and `Index`. Fully compatible with PostgreSQL!

### Existing SQLite Data Audit (`backend/shop_tycoon.db`)
- **Backup created:** `backend/backups/shop_tycoon_sqlite_backup.db` (266,240 bytes, original untouched).
- **Total application tables:** 13 (plus Alembic metadata table `alembic_version` at revision `dda50e8fac30`).
- **Total application records to migrate:** **337 rows** across all 13 tables:
  - `business_state`: 1 | `stores`: 1 | `suppliers`: 3 | `products`: 10 | `game_days`: 5
  - `inventories`: 10 | `operations`: 84 | `operation_items`: 117 | `finance_transactions`: 84
  - `automation_rules`: 1 | `automation_logs`: 1 | `demand_profiles`: 10 | `demand_adaptation_logs`: 10
- **Data types observed:** `INTEGER` PKs/FKs, `NUMERIC(12, 2)` / `NUMERIC(12, 4)` / `NUMERIC(8, 2)` / `NUMERIC(4, 2)` monetary/demand values, ISO-8601 `DATETIME` strings, `BOOLEAN` (`0`/`1` in SQLite -> native `boolean` in PostgreSQL), nullable FKs (`operations.game_day_id` has 5 NULLs, `operations.supplier_id` has 81 NULLs, `business_state.unlocked_at_chain` has 1 NULL).

---

## 2. Target Architecture

### Classic Vite + React + TypeScript Frontend Structure
```text
frontend/
├── public/
├── src/
│   ├── components/
│   │   ├── common/
│   │   │   └── ToastProvider.tsx
│   │   ├── layout/
│   │   │   └── AppLayout.tsx
│   │   ├── store/
│   │   │   └── StoreWorldCanvas.tsx
│   │   └── ui/
│   │       └── ui.tsx
│   ├── pages/
│   │   ├── DashboardPage.tsx
│   │   ├── StoreWorldPage.tsx
│   │   ├── InventoryPage.tsx
│   │   ├── PurchasesPage.tsx
│   │   ├── SalesPage.tsx
│   │   ├── FinancePage.tsx
│   │   ├── OperationsPage.tsx
│   │   ├── AutomationPage.tsx
│   │   ├── DemandPage.tsx
│   │   └── ProgressionPage.tsx
│   ├── hooks/
│   │   └── useShopData.ts
│   ├── services/
│   │   └── api.ts
│   ├── types/
│   │   └── api.ts
│   ├── utils/
│   │   └── format.ts
│   ├── App.tsx
│   ├── App.css
│   ├── index.css
│   └── main.tsx
├── index.html
├── package.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
└── vite.config.ts
```

### File Move Plan (Frontend)
| Old Path | New Path | Reason |
|---|---|---|
| `src/app/App.tsx` | `src/App.tsx` + `src/components/layout/AppLayout.tsx` | Classic Vite root component in `src/`, layout chrome separated cleanly |
| `src/components/format.ts` | `src/utils/format.ts` | Pure formatting helpers belong in `utils/` |
| `src/components/ui.tsx` | `src/components/ui/ui.tsx` | Reusable UI primitives grouped in `components/ui/` |
| `src/components/ToastProvider.tsx` | `src/components/common/ToastProvider.tsx` | Shared cross-cutting notification provider |
| `src/components/StoreWorldCanvas.tsx` | `src/components/store/StoreWorldCanvas.tsx` | Domain-specific store world visualization |
| *(removed)* `src/app/` | *(deleted after verifying empty)* | Eliminates redundant wrapper directory |

### Backend & Database Architecture (PostgreSQL 16 + Docker + Neon)
- **Driver:** `psycopg[binary]>=3.2.0` (psycopg 3 — modern native sync/async driver with full SQLAlchemy 2.x dialect `postgresql+psycopg://`).
- **Centralized env config (`backend/.env` / `.env.example`):**
  - `DATABASE_URL` — primary application connection string (local Docker PostgreSQL or Neon pooled `-pooler` endpoint with `sslmode=require`).
  - `DATABASE_URL_UNPOOLED` — optional direct connection string used by Alembic migrations and data migration tools when Neon pooling is enabled.
  - `APP_ENV`, `DEBUG`, `CORS_ORIGINS`.
  - No silent fallback to SQLite: missing or non-PostgreSQL `DATABASE_URL` raises a clear startup configuration error.
- **Docker Compose (`docker-compose.yml`):**
  - `db`: `postgres:16-alpine`, persistent named volume `shop_tycoon_pgdata`, port `5432`, healthcheck (`pg_isready`), restart policy `unless-stopped`, credentials driven by `.env`.
  - Optional `backend` service profile/definition using `db:5432` internally while local host runs use `localhost:5432`.
- **Schema Management:** Strictly via Alembic (`alembic upgrade head`). `Base.metadata.create_all()` removed from FastAPI lifespan.

---

## 3. Data Migration Plan (`SQLite -> PostgreSQL`)

1. Backup verified at `backend/backups/shop_tycoon_sqlite_backup.db`; original `backend/shop_tycoon.db` opened **read-only** (`mode=ro`).
2. Start Docker PostgreSQL 16 (`docker compose up -d db`) and wait for healthy status.
3. Run `alembic upgrade head` against PostgreSQL to create all 13 tables, constraints, FKs, and indexes cleanly.
4. Run `backend/scripts/migrate_sqlite_to_postgres.py`:
   - Supports `--dry-run` verification mode (zero writes).
   - Refuses blind duplicate imports if target tables already contain rows (unless verified identical / explicit `--truncate` flag on staging DB).
   - Migrates tables in strict topological foreign-key dependency order:
     1. `business_state`
     2. `stores`
     3. `suppliers`
     4. `game_days`
     5. `products`
     6. `inventories`
     7. `operations`
     8. `operation_items`
     9. `finance_transactions`
     10. `automation_rules`
     11. `automation_logs`
     12. `demand_profiles`
     13. `demand_adaptation_logs`
   - Preserves exact integer PKs, parses UTC datetimes safely, preserves `Decimal` values with zero float conversion, converts SQLite `0/1` booleans to Python `bool`, preserves `NULL`s.
   - Wraps the entire migration in a single PostgreSQL transaction (all-or-nothing rollback on any failure).
   - Synchronizes all PostgreSQL `SERIAL` / identity sequences (`setval(pg_get_serial_sequence(...), MAX(id))`) so subsequent inserts never collide with migrated PKs.
   - Verifies exact row counts per table, foreign-key integrity, and financial ledger totals, then generates `docs/DATABASE_MIGRATION_REPORT.md`.

---

## 4. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Broken TypeScript imports after moving frontend files | Update all relative imports systematically and verify with `npx tsc -b` and `npm run build` |
| PostgreSQL sequence out-of-sync after explicit PK inserts (`duplicate key violates unique constraint`) | Explicitly advance every table's sequence via `pg_get_serial_sequence` + `setval(..., MAX(id), true)` and test inserting new rows immediately after migration |
| Neon pooled connection failing during Alembic migrations | Support `DATABASE_URL_UNPOOLED` in `alembic/env.py` and document pooled vs direct endpoints clearly |
| Neon scale-to-zero dropping idle connections | Enable `pool_pre_ping=True` and `pool_recycle=300` on SQLAlchemy engine |
| Accidental loss or overwrite of original SQLite data | Backup created beforehand; migration script opens SQLite read-only and never deletes or modifies the source file |
| Secret leakage in logs or Git | Never log `DATABASE_URL` credentials; add `.env` and `backend/backups/` to `.gitignore` |

---

## 5. Verification & Testing Plan

- **Frontend:** `npm install`, `npx tsc -b`, `npm run build`, verify `/src/main.tsx` -> `src/App.tsx` entry chain, verify live UI against PostgreSQL backend.
- **Backend & PostgreSQL:** `docker compose up -d db`, `alembic upgrade head`, dry-run + live data migration, compare SQLite vs PostgreSQL row counts & reconciliation totals, run full `pytest -v` against PostgreSQL, verify new writes (create product, purchase, sale, insufficient funds/stock, reconciliation), restart Docker PostgreSQL (`docker compose down && docker compose up -d db`) to prove Docker volume persistence!
