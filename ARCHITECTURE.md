[← Back to README](README.md) · [Quick Start](QUICK_START.md) · [Walkthrough](WALKTHROUGH.md) · **Architecture** · [Cloud & Neon Deploy](DEPLOYMENT.md) · [Troubleshooting](TROUBLESHOOTING.md)

---

# Architecture & Tech Stack Overview

Shop Tycoon uses a clean **layered Full-Stack architecture** where the backend is the **Single Source of Truth** for all accounting, stock validation, authentication, and row-level locking.

---

## System Flow

```mermaid
flowchart TB
    Browser["Browser (Vercel / localhost)"] --> Router["React 18 + React Router DOM v6 (ProtectedRoute + AppLayout)"]
    Router --> Query["TanStack Query v5 (queryKeys.ts targeted invalidation)"]
    Query --> Client["services/api.ts (credentials: include + X-CSRF-Token + silent 401 refresh)"]
    Client -->|"HTTPS /api/v1/*"| FastAPI["Async FastAPI (backend/app/main.py)"]
    FastAPI --> Auth["Depends(get_current_user) + CSRF check"]
    FastAPI --> Services["9 Async Domain Services + SELECT ... FOR UPDATE"]
    Services --> ORM["Async SQLAlchemy 2.x (15 PostgreSQL Models)"]
    ORM -->|"psycopg 3 async (pool_pre_ping=True)"| PG[("PostgreSQL 16 (Docker / Neon)")]
    Alembic["Async Alembic (run_sync + DATABASE_URL_UNPOOLED)"] --> PG
```

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python 3.12+, Async FastAPI, Async SQLAlchemy 2.x (`create_async_engine`, `AsyncSession`), `psycopg 3`, Pydantic v2, Async Alembic (`run_sync`), `pwdlib[argon2]`, `PyJWT`, `Decimal` |
| **Database** | PostgreSQL 16 (Docker locally with volume `shop_tycoon_pgdata`; Neon Cloud in production) |
| **Frontend** | React 18, TypeScript 5 (`strict`), Vite 6, React Router DOM v6, Tailwind CSS v4, TanStack Query v5, Recharts, Lucide React |
| **Testing** | Pytest, `pytest-asyncio`, `httpx.AsyncClient` (`ASGITransport`) against isolated PostgreSQL (`shop_tycoon_test`) |

---

## Core Engineering Highlights

1. **Exact Accounting (`Decimal` / `NUMERIC`):**
   - `Cash Balance = SUM(finance_transactions.amount)`
   - `Gross Profit = Revenue - COGS`, `Net Profit = Gross Profit - Operating Expenses`
   - Inventory purchases move cash into `Inventory Value` (weighted average cost stored at `NUMERIC(12, 4)`), and sales lock immutable `unit_cost_snapshot` values.
   - `FinanceService.reconcile()` verifies 6 invariants including `Cash + Inventory = Initial Capital + Net Profit - Owner Withdrawals`.
2. **Pessimistic Row Locking (`SELECT ... FOR UPDATE`):**
   - `SalesService.execute_sale` locks `inventories` ordered strictly by `product_id ASC` (`with_for_update()`) to prevent overselling and deadlocks, returning `409 Conflict` on shortage.
   - `PurchaseService` and `FinanceService` lock the owned `stores` row to serialize cash balance checks.
   - `AutomationService.run_check` wraps each auto-reorder in a PostgreSQL `SAVEPOINT` (`async with db.begin_nested():`).
3. **Multi-User Security & Data Isolation:**
   - Argon2 password hashing, JWT `access_token` + rotating `refresh_token` (SHA-256 hash stored in DB with reuse detection) in `HttpOnly` cookies + Double-Submit Cookie CSRF (`X-CSRF-Token`).
   - Strict `owner_id` scoping across all 15 tables prevents cross-user IDOR access; logout clears TanStack Query cache (`queryClient.clear()`).

---

## Directory Layout

```text
shop-tycoon/
├── docker-compose.yml              # PostgreSQL 16 + persistent volume
├── backend/
│   ├── run.py                      # Windows-safe Uvicorn runner (SelectorEventLoop)
│   ├── alembic/                    # Async schema migrations (15 tables)
│   ├── scripts/                    # claim_legacy_data.py, migrate_sqlite_to_postgres.py
│   ├── tests/                      # 22 async PostgreSQL tests (incl. FOR UPDATE races)
│   └── app/
│       ├── main.py                 # FastAPI app, CORS, async lifespan
│       ├── api/                    # auth.py, deps.py, catalog.py, operations_finance.py, gameplay.py
│       ├── core/                   # config.py, security.py, decimal_utils.py, exceptions.py, loop.py
│       ├── database/               # session.py (AsyncEngine/AsyncSession), seed.py
│       ├── models/entities.py      # 15 SQLAlchemy 2.x models
│       ├── schemas/                # Pydantic v2 contracts
│       └── services/               # 9 async domain services
└── frontend/
    ├── vercel.json                 # SPA routing rewrite for Vercel
    ├── .env.production             # Render production API URL
    └── src/
        ├── main.tsx & App.tsx      # Bootstrap + React Router DOM routes
        ├── components/             # auth/, layout/, store/StoreWorldCanvas.tsx, common/, ui/
        ├── pages/                  # Login, Register + 10 protected pages
        ├── hooks/                  # queryKeys.ts + targeted useShopData.ts
        ├── services/api.ts         # Cookie + CSRF REST client with silent 401 refresh
        └── types/ & utils/         # Shared TS contracts & formatters
```
