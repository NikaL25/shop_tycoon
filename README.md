# Shop Tycoon — From Stall to Retail Chain

Full-stack retail management simulator built with **Python 3.12+ / Async FastAPI / Async SQLAlchemy 2.x / PostgreSQL 16 (`psycopg 3`) / Alembic** on the backend and a classic **Vite + React 18 + TypeScript + React Router DOM + Tailwind CSS + TanStack Query + Recharts** architecture on the frontend.

Supports **Docker Compose PostgreSQL 16** for local development and **Neon Cloud PostgreSQL** (with SSL and pooled/direct endpoints) via a single `DATABASE_URL` environment configuration.

> **UI Language:** The web application interface is written in clear, friendly English (B1–B2 level). Technical architecture, migration reports, and interview preparation guides are located in [`docs/`](docs/).

---

## Key Features

- **Interactive Evolving Store World:** Isometric SVG store scene that physically transforms across Stage 1 (Street Stall), Stage 2 (Neighborhood Shop), and Stage 3 (Retail Chain Flagship), displaying live shelf quantities, low-stock warnings, storage room pallets, and animated shoppers.
- **Exact Financial Accounting (`Decimal` / `NUMERIC`):**
  - Strictly separates **Cash Flow** from **Accrual Profit (P&L)**.
  - Purchasing inventory moves cash into Inventory Value (asset swap, not an immediate loss); **Cost of Goods Sold (COGS)** is recorded only when items are sold using immutable historical `unit_cost_snapshot` values.
  - **Owner Withdrawals** are tracked as a separate ledger transaction and never reduce Net Profit.
  - **6-Point Live Financial Reconciliation Audit** verifies Initial Capital, Cash Ledger Sum, Sales Revenue vs Line Items, COGS Integrity, Zero Negative Stock, and the Accounting Equation (`Cash + Inventory = Initial Capital + Net Profit - Owner Withdrawals`).
- **Multi-User Authentication & Strict Data Isolation:**
  - Registration (`POST /api/v1/auth/register`), Login, Refresh Token Rotation with reuse detection, Logout, and Session check (`/api/v1/auth/me`).
  - Argon2 password hashing (`pwdlib[argon2]`), signed JWT access & refresh tokens (`PyJWT`) stored in `HttpOnly` cookies with Double-Submit Cookie CSRF protection (`csrf_token` + `X-CSRF-Token`) plus HTTP Bearer support in Swagger `/docs`.
  - Every new account atomically receives its own isolated `BusinessState`, `Sunrise Corner Stall`, `\$1,500.00` starting capital, and starter inventory. Users can never read or mutate another user's stores, operations, products, or rules.
- **Atomic Purchases & Sales with Pessimistic Row Locking (`SELECT ... FOR UPDATE`):** Multi-item purchases and sales run inside async PostgreSQL transactions. `SalesService.execute_sale` locks `Inventory` rows ordered by `product_id ASC` (`with_for_update()`) to prevent race conditions and deadlocks, aborting the entire sale with `409 Conflict` on shortage; `PurchaseService` and `FinanceService` lock the store row to serialize cash checks.
- **Reproducible Game Day Simulation:** Seed-based customer traffic generator routing every simulated purchase through `SalesService` and charging daily store operating costs safely.
- **Auto-Reorder Automation:** Configurable low-stock rules (`stock < minimum_quantity → reorder_quantity`) that execute real purchases through `PurchaseService`, guard against duplicate triggers, and log `EXECUTED` / `FAILED` outcomes with exact failure reasons.
- **Transparent Demand Adaptation:** Exponential smoothing (`D_new = alpha * A + (1 - alpha) * D_old`, default `alpha = 0.30`) persisted in PostgreSQL with full history and non-destructive reset to baseline. Historical sales are never altered.
- **Multi-Store Progression:** Unlock up to 5 independent branches in Stage 3, each with isolated cash balance, inventory, operations, automation rules, and demand profiles, plus combined Network Analytics.

---

## Screenshots

| Command Center Dashboard (PostgreSQL Live) | Interactive Store World (Lvl 2 Shop) |
|---|---|
| ![Dashboard](screenshots/01_dashboard.png) | ![Store World](screenshots/02_store_world.png) |

| Wholesale Supplier Market | Finance & 6-Point Reconciliation Audit |
|---|---|
| ![Suppliers Market](screenshots/03_suppliers_market.png) | ![Finance & Reconciliation](screenshots/04_finance_reconciliation.png) |

| Auto-Reorder Automation | Demand Forecast Adaptation |
|---|---|
| ![Automation](screenshots/06_automation.png) | ![Demand Adaptation](screenshots/07_demand_adaptation.png) |

| Business Growth & Network | Mobile Responsive Dashboard |
|---|---|
| ![Business Growth](screenshots/08_business_growth.png) | ![Mobile Dashboard](screenshots/09_mobile_dashboard.png) |

---

## Tech Stack

- **Backend:** Python 3.12+, Async FastAPI, Async SQLAlchemy 2.x (`create_async_engine`, `AsyncSession`), `psycopg 3` (`psycopg[binary]`), `pwdlib[argon2]`, `PyJWT`, Pydantic v2, Async Alembic (`run_sync`), Pytest + `pytest-asyncio`, `Decimal`
- **Database:** PostgreSQL 16 (Docker locally + Neon Cloud PostgreSQL ready)
- **Frontend:** React 18, TypeScript 5, React Router DOM v6, Vite 6, Tailwind CSS v4, TanStack Query v5 (targeted query invalidation), Recharts, Lucide React
- **Infrastructure:** Docker Compose (persistent named volume `shop_tycoon_pgdata`, healthchecks)
- **API Docs:** Built-in Swagger UI (`/docs`) and OpenAPI 3.1 (`/openapi.json`)

---

## Project Structure

### Frontend (Classic Vite + React + TypeScript)
```text
frontend/
├── index.html
├── package.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── vite.config.ts
└── src/
    ├── main.tsx                    # React root entry point (mounts <App /> into #root)
    ├── App.tsx                     # Root composition (QueryClientProvider, ToastProvider, BrowserRouter, AuthProvider, Routes)
    ├── App.css                     # App-level animations
    ├── index.css                   # Tailwind CSS v4 & base styles
    ├── vite-env.d.ts               # Vite environment typings
    ├── components/
    │   ├── auth/AuthProvider.tsx   # Session state, login/register/logout + cache clearing
    │   ├── auth/ProtectedRoute.tsx # Auth guard redirecting unauthenticated visitors to /login
    │   ├── common/ToastProvider.tsx
    │   ├── layout/AppLayout.tsx    # NavLink sidebar, store scope selector, <Outlet />
    │   ├── store/StoreWorldCanvas.tsx
    │   └── ui/ui.tsx
    ├── pages/                      # 12 pages (Login, Register + 10 protected gameplay pages)
    ├── hooks/queryKeys.ts          # Centralized TanStack Query key registry
    ├── hooks/useShopData.ts        # Targeted TanStack Query hooks & mutations
    ├── services/api.ts             # Cookie+CSRF REST API client with silent 401 token refresh
    ├── types/api.ts                # Shared API contracts
    └── utils/format.ts             # Currency, date, and label formatters
```

### Backend (Async FastAPI + SQLAlchemy 2.x + PostgreSQL)
```text
backend/
├── alembic.ini
├── alembic/                        # Async PostgreSQL schema migrations (run_sync)
├── Dockerfile
├── pytest.ini                      # pytest-asyncio auto configuration
├── requirements.txt
├── run.py                          # Cross-platform Uvicorn runner (SelectorEventLoop on Windows)
├── .env.example
├── scripts/
│   ├── claim_legacy_data.py        # Admin script to assign pre-auth legacy rows to a user
│   └── migrate_sqlite_to_postgres.py
├── tests/                          # Async Pytest suite (auth, isolation, concurrency & commerce)
└── app/
    ├── main.py                     # Async FastAPI app + lifespan DB/schema checks + engine disposal
    ├── api/                        # Versioned async REST routers (/api/v1/*) + auth deps
    ├── core/                       # Env config (Docker/Neon/JWT), Argon2/JWT security, Decimal utils, errors
    ├── database/                   # AsyncEngine, AsyncSessionLocal, get_db, global/per-user seed
    ├── models/                     # 15 SQLAlchemy 2.x ORM models (incl. User & RefreshToken)
    ├── schemas/                    # Pydantic v2 request/response schemas
    └── services/                   # Async business logic services with SELECT FOR UPDATE locking
```

---

## Prerequisites

- **Docker Desktop** (or Docker Engine + Docker Compose v2)
- **Python 3.12+** (tested on Python 3.13)
- **Node.js 20+** & **npm 10+**
- **Git**

---

## Setup & Running Locally (Docker PostgreSQL 16)

### 1. Start PostgreSQL 16 in Docker

```powershell
# Optional: copy .env.example to .env if you want custom credentials or port
copy .env.example .env

# Start PostgreSQL 16 with persistent Docker volume (shop_tycoon_pgdata)
docker compose up -d db

# Verify container status is (healthy)
docker compose ps
```

**Stopping PostgreSQL safely (keeps all data intact):**
```powershell
docker compose down
```

> **Warning:** Never run `docker compose down -v` unless you intentionally want to permanently erase the `shop_tycoon_pgdata` Docker volume and all database data.

*(Optional: you can also run the backend inside Docker via `docker compose --profile full up -d --build`, where the container connects to hostname `db:5432` automatically.)*

### 2. Configure Backend `.env` & Install Dependencies

```powershell
cd backend
copy .env.example .env
# Edit backend/.env so DATABASE_URL matches your Docker credentials/port
# and set a strong JWT_SECRET_KEY (at least 16 characters, never commit real secrets):
# DATABASE_URL=postgresql+psycopg://shop_user:shop_password@localhost:5432/shop_tycoon
# JWT_SECRET_KEY=replace-with-a-long-random-secret-at-least-32-chars

python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Apply Alembic Migrations to PostgreSQL

```powershell
cd backend
alembic upgrade head
```

### 4. (Optional) Claim Pre-Auth Legacy Data or Migrate SQLite

If you have existing pre-auth rows in PostgreSQL (`owner_id IS NULL`) from an earlier single-tenant database, the Alembic migration preserves them untouched without assigning them to a random user. After registering your account, you can safely inspect and assign those legacy rows via the admin CLI script:

```powershell
cd backend
# Dry run first (writes nothing)
python scripts/claim_legacy_data.py --email your@email.com --dry-run

# Assign legacy rows atomically to your registered account
python scripts/claim_legacy_data.py --email your@email.com
```

If you are migrating directly from a legacy `backend/shop_tycoon.db` SQLite file:

```powershell
cd backend
python scripts/migrate_sqlite_to_postgres.py --dry-run
python scripts/migrate_sqlite_to_postgres.py
```

The migration script preserves exact primary keys, foreign keys, `Decimal` values, UTC timestamps, synchronizes PostgreSQL sequences, refuses duplicate imports, and generates [`docs/DATABASE_MIGRATION_REPORT.md`](docs/DATABASE_MIGRATION_REPORT.md).

### 5. Start Backend & Frontend

**Terminal 1 — Async Backend:**
```powershell
cd backend
# Recommended on Windows (automatically configures SelectorEventLoop required by async psycopg 3):
python run.py --host 127.0.0.1 --port 8000 --reload

# On macOS / Linux / Docker:
# uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- API: `http://127.0.0.1:8000/api/v1`
- Swagger UI: `http://127.0.0.1:8000/docs` (use `POST /api/v1/auth/register` or `/login`, then click **Authorize** with the returned `access_token`)

**Terminal 2 — Frontend (React Router DOM):**
```powershell
cd frontend
npm install
npm run dev
```
- Web App: `http://127.0.0.1:5173` (redirects to `/login` when signed out; register at `/register` to bootstrap your starter store automatically)

---

## Connecting to Neon Cloud PostgreSQL

Neon is a managed serverless PostgreSQL cloud platform — do **not** run Neon inside Docker. Switch your backend to Neon purely via `backend/.env` with zero code changes:

1. Create a free project in the [Neon Console](https://console.neon.tech).
2. Copy BOTH connection strings from your Neon project dashboard:
   - **Pooled connection string** (hostname contains `-pooler`) → set as `DATABASE_URL` for application traffic.
   - **Direct (unpooled) connection string** (no `-pooler`) → set as `DATABASE_URL_UNPOOLED` for Alembic migrations and bulk data migration.
3. Update `backend/.env`:
   ```env
   DATABASE_URL=postgresql+psycopg://<user>:<password>@<endpoint>-pooler.<region>.aws.neon.tech/<dbname>?sslmode=require
   DATABASE_URL_UNPOOLED=postgresql+psycopg://<user>:<password>@<endpoint>.<region>.aws.neon.tech/<dbname>?sslmode=require
   APP_ENV=production
   DEBUG=false
   ```
   *(Standard `postgresql://` strings pasted straight from Neon are automatically normalized to `postgresql+psycopg://` with `sslmode=require` by `app/core/config.py`.)*
4. Apply Alembic migrations against Neon (automatically uses `DATABASE_URL_UNPOOLED`):
   ```powershell
   cd backend
   alembic upgrade head
   ```
5. Optionally copy local data into Neon using the same migration script, then start `uvicorn app.main:app`.

> **Note:** Credentials for a live Neon account were not provided in this workspace, so Neon integration is configured, unit-tested (`test_postgres_url_validation_and_neon_ssl`), and ready for immediate connection once you supply your Neon URLs in `backend/.env`.

---

## Running Automated Tests (PostgreSQL)

Pytest runs against an isolated PostgreSQL test database (`shop_tycoon_test`, created and migrated via Alembic automatically) so your primary `shop_tycoon` database is never affected:

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v       # macOS/Linux: pytest -v
```

Frontend production typecheck & build:
```powershell
cd frontend
npx tsc -b
npm run build
```

---

## Troubleshooting Common Issues

| Symptom | Cause | Fix |
|---|---|---|
| `FATAL: password authentication failed for user "shop_user"` on `localhost:5432` | A native PostgreSQL service on Windows/macOS is already listening on port `5432`, intercepting connections meant for Docker. | Set `POSTGRES_PORT=5433` in root `.env`, run `docker compose up -d db`, and point `DATABASE_URL` in `backend/.env` to `localhost:5433`. |
| `Unable to connect to PostgreSQL...` at startup | Docker PostgreSQL container is stopped or `.env` is missing. | Run `docker compose up -d db` and verify `docker compose ps` shows `(healthy)`. |
| `PostgreSQL schema is missing required tables` | Alembic migrations have not been applied yet. | Run `cd backend && alembic upgrade head`. |
| `DATABASE_URL must point to PostgreSQL, not SQLite` | `backend/.env` still contains a `sqlite://` URL. | Replace `DATABASE_URL` with your PostgreSQL connection string from `backend/.env.example`. |
| `Psycopg cannot use the 'ProactorEventLoop' to run in async mode` on Windows | Running `uvicorn` CLI directly on Windows uses Python's default `ProactorEventLoop`, which is unsupported by async `psycopg 3`. | Start the server with `python run.py` (or pass `--loop app.core.loop:selector_loop_factory` to `uvicorn`). |
| `403 Forbidden` with CSRF message on `POST`/`PATCH`/`DELETE` | Cookie-authenticated mutating requests require the `X-CSRF-Token` header matching the `csrf_token` cookie. | Use the built-in frontend `api.ts` client (sends `X-CSRF-Token` automatically) or authenticate with an `Authorization: Bearer <token>` header in Swagger/API tools. |
| Neon migration fails with prepared statement or `search_path` error | Alembic ran through Neon's `-pooler` endpoint instead of the direct endpoint. | Set `DATABASE_URL_UNPOOLED` to Neon's direct (non-`-pooler`) connection string in `backend/.env`. |

---

## Documentation

- [`docs/REFACTORING_PLAN.md`](docs/REFACTORING_PLAN.md) — Pre-refactoring audit, file move plan, and PostgreSQL migration strategy.
- [`docs/DATABASE_MIGRATION_REPORT.md`](docs/DATABASE_MIGRATION_REPORT.md) — Verified table-by-table SQLite → PostgreSQL row comparison and ledger checksum.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — System architecture with Mermaid diagrams.
- [`docs/DATABASE_DESIGN.md`](docs/DATABASE_DESIGN.md) — ER diagram, PostgreSQL constraints, and financial equations.
- [`docs/DEVELOPMENT_GUIDE.md`](docs/DEVELOPMENT_GUIDE.md) — Middle/Senior engineering guide explaining PostgreSQL, Docker volumes, Neon, SQLAlchemy, Alembic, React `main.tsx`/`App.tsx`, and all core concepts.
- [`docs/AI_DEVELOPMENT_LOG.md`](docs/AI_DEVELOPMENT_LOG.md) — Honest record of AI-assisted development workflow.
