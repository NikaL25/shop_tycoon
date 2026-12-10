# Shop Tycoon — From Stall to Retail Chain

Full-stack retail management simulator built with **Python 3.12+ / FastAPI / SQLAlchemy 2.x / PostgreSQL 16 (`psycopg 3`) / Alembic** on the backend and a classic **Vite + React 18 + TypeScript + Tailwind CSS + TanStack Query + Recharts** architecture on the frontend.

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
- **Atomic Purchases & Sales:** Multi-item purchases and sales run inside PostgreSQL transactions. Insufficient funds abort purchases cleanly; insufficient stock on any single item aborts the entire sale with zero partial mutations.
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

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2.x, `psycopg 3` (`psycopg[binary]`), Pydantic v2, Alembic, Pytest, `Decimal`
- **Database:** PostgreSQL 16 (Docker locally + Neon Cloud PostgreSQL ready)
- **Frontend:** React 18, TypeScript 5, Vite 6, Tailwind CSS v4, TanStack Query v5, Recharts, Lucide React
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
    ├── App.tsx                     # Root composition (QueryClientProvider, ToastProvider, AppLayout)
    ├── App.css                     # App-level animations
    ├── index.css                   # Tailwind CSS v4 & base styles
    ├── vite-env.d.ts               # Vite environment typings
    ├── components/
    │   ├── common/ToastProvider.tsx
    │   ├── layout/AppLayout.tsx
    │   ├── store/StoreWorldCanvas.tsx
    │   └── ui/ui.tsx
    ├── pages/                      # 10 feature pages
    ├── hooks/useShopData.ts        # TanStack Query hooks
    ├── services/api.ts             # Typed REST API client (never talks to DB directly)
    ├── types/api.ts                # Shared API contracts
    └── utils/format.ts             # Currency, date, and label formatters
```

### Backend (FastAPI + SQLAlchemy 2.x + PostgreSQL)
```text
backend/
├── alembic.ini
├── alembic/                        # PostgreSQL schema migrations
├── Dockerfile
├── requirements.txt
├── .env.example
├── scripts/
│   └── migrate_sqlite_to_postgres.py
├── tests/                          # Pytest suite running against PostgreSQL (shop_tycoon_test)
└── app/
    ├── main.py                     # FastAPI app + startup DB/schema verification
    ├── api/                        # Versioned REST routers (/api/v1/*)
    ├── core/                       # Env config (Docker & Neon), Decimal utils, error handlers
    ├── database/                   # PostgreSQL SQLAlchemy Engine, SessionLocal, seed
    ├── models/                     # 13 SQLAlchemy 2.x ORM models
    ├── schemas/                    # Pydantic v2 request/response schemas
    └── services/                   # Business logic services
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
# Edit backend/.env so DATABASE_URL matches your Docker credentials/port:
# DATABASE_URL=postgresql+psycopg://shop_user:shop_password@localhost:5432/shop_tycoon

python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Apply Alembic Migrations to PostgreSQL

```powershell
cd backend
alembic upgrade head
```

### 4. (Optional) Migrate Existing SQLite Data to PostgreSQL

If you have existing data in `backend/shop_tycoon.db`:

```powershell
cd backend
# Step 1: Dry-run validation (reads SQLite read-only, writes nothing)
python scripts/migrate_sqlite_to_postgres.py --dry-run

# Step 2: Execute transactional migration + sequence sync + verification report
python scripts/migrate_sqlite_to_postgres.py
```

The script preserves exact primary keys, foreign keys, `Decimal` values, UTC timestamps, synchronizes PostgreSQL sequences, refuses duplicate imports, and generates [`docs/DATABASE_MIGRATION_REPORT.md`](docs/DATABASE_MIGRATION_REPORT.md).

### 5. Start Backend & Frontend

**Terminal 1 — Backend:**
```powershell
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- API: `http://127.0.0.1:8000/api/v1`
- Swagger UI: `http://127.0.0.1:8000/docs`

**Terminal 2 — Frontend:**
```powershell
cd frontend
npm install
npm run dev
```
- Web App: `http://127.0.0.1:5173`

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
| Neon migration fails with prepared statement or `search_path` error | Alembic ran through Neon's `-pooler` endpoint instead of the direct endpoint. | Set `DATABASE_URL_UNPOOLED` to Neon's direct (non-`-pooler`) connection string in `backend/.env`. |

---

## Documentation

- [`docs/REFACTORING_PLAN.md`](docs/REFACTORING_PLAN.md) — Pre-refactoring audit, file move plan, and PostgreSQL migration strategy.
- [`docs/DATABASE_MIGRATION_REPORT.md`](docs/DATABASE_MIGRATION_REPORT.md) — Verified table-by-table SQLite → PostgreSQL row comparison and ledger checksum.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — System architecture with Mermaid diagrams.
- [`docs/DATABASE_DESIGN.md`](docs/DATABASE_DESIGN.md) — ER diagram, PostgreSQL constraints, and financial equations.
- [`docs/DEVELOPMENT_GUIDE.md`](docs/DEVELOPMENT_GUIDE.md) — Middle/Senior engineering guide explaining PostgreSQL, Docker volumes, Neon, SQLAlchemy, Alembic, React `main.tsx`/`App.tsx`, and all core concepts.
- [`docs/AI_DEVELOPMENT_LOG.md`](docs/AI_DEVELOPMENT_LOG.md) — Honest record of AI-assisted development workflow.
