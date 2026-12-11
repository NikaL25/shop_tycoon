<div align="center">

# Shop Tycoon — From Stall to Retail Chain

**A full-stack multi-user retail business simulator featuring real double-entry-style Decimal accounting, PostgreSQL row-level locking, reproducible day simulation, auto-reordering, and an evolving interactive store world.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white)](https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/)
[![Swagger API](https://img.shields.io/badge/Live%20API%20Docs-Render-46E3B7?style=for-the-badge&logo=render&logoColor=black)](https://shop-tycoon.onrender.com/docs)

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Pytest](https://img.shields.io/badge/Tests-22%20Async%20Passing-10B981?logo=pytest&logoColor=white)](#running-automated-tests)

[Live Demo](https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/) · [Backend Health](https://shop-tycoon.onrender.com/api/v1/health) · [API Docs (Swagger)](https://shop-tycoon.onrender.com/docs) · [Quick Start](QUICK_START.md) · [Create Account & Walkthrough](WALKTHROUGH.md) · [Screenshots](#screenshots) · [Features](#key-features) · [Architecture](ARCHITECTURE.md) · [Cloud & Neon Deploy](DEPLOYMENT.md) · [Troubleshooting](TROUBLESHOOTING.md) 

<br />

![Shop Tycoon Command Center Dashboard](screenshots/01_dashboard.png)

</div>

> **Try It Live:** Open **[https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/](https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/)**, click **Create an account** (`/register`), and start playing immediately with `$1,500.00` starting capital! *(First request may take ~30s while Render's free tier wakes up.)*

---

## What Is Shop Tycoon?

**Shop Tycoon** lets you start out with a small street stall (**Sunrise Corner Stall**) and `$1,500.00` in starting capital, then gradually grow your business into a **Neighborhood Shop** and a **Multi-Store Retail Chain** with up to 5 independent branches.

Unlike a basic CRUD demo, every action in the app triggers real backend business logic inside **async PostgreSQL transactions**:
- Buying stock turns cash into **Inventory Value** (an asset swap rather than an immediate loss).
- **Cost of Goods Sold (COGS)** is recorded only when items actually sell, using immutable historical cost snapshots (`unit_cost_snapshot`).
- **Owner Withdrawals** lower your cash balance without distorting **Net Profit**.
- A live **6-Point Financial Reconciliation Audit** verifies that `Cash + Inventory Value = Initial Capital + Net Profit - Owner Withdrawals` down to the cent.
- Every player gets a **private, isolated account** protected by Argon2 password hashing, JWT `HttpOnly` cookies, CSRF protection, and PostgreSQL `SELECT ... FOR UPDATE` row locking.

---

## Quick Start (Run Locally in 3 Minutes)

### Prerequisites

Before you begin, make sure you have these tools installed:
- **Docker Desktop** (or Docker Engine + Docker Compose v2)
- **Python 3.12+** (tested on Python 3.13)
- **Node.js 20+** and **npm 10+**
- **Git**

---

### Step 1 — Clone the Repository & Start PostgreSQL 16

Open a terminal in your project folder and launch PostgreSQL inside Docker:

```bash
git clone <your-repo-url>
cd shop-tycoon

# Start PostgreSQL 16 with a persistent Docker volume (shop_tycoon_pgdata)
docker compose up -d db

# Confirm that the database container shows "(healthy)"
docker compose ps
```

> **Tip (Port 5432 already in use?):** If a local PostgreSQL service is already running on port `5432`, copy `.env.example` to `.env` in the repository root, set `POSTGRES_PORT=5433`, run `docker compose up -d db`, and use port `5433` in `backend/.env` below.

---

### Step 2 — Configure & Start the Backend (Terminal 1)

#### Windows (PowerShell)
```powershell
cd backend
copy .env.example .env

# Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install Python dependencies
pip install -r requirements.txt

# Apply PostgreSQL database migrations
alembic upgrade head

# Start the async FastAPI server (uses SelectorEventLoop on Windows for async psycopg 3)
python run.py --host 127.0.0.1 --port 8000 --reload
```

#### macOS / Linux
```bash
cd backend
cp .env.example .env

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt

# Apply PostgreSQL database migrations
alembic upgrade head

# Start the async FastAPI server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

> **Important (`backend/.env` check):** Open `backend/.env` and double-check two settings:
> 1. `DATABASE_URL` matches your Docker credentials and port (default: `postgresql+psycopg://shop_user:change_me_local_password@localhost:5432/shop_tycoon` — make sure the password matches `.env` or `docker-compose.yml`).
> 2. `JWT_SECRET_KEY` is at least 16 characters long (you can generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`).

Once the backend is up and running, you can check:
- **Health Check:** `http://127.0.0.1:8000/api/v1/health`
- **Swagger API Docs:** `http://127.0.0.1:8000/docs`

---

### Step 3 — Start the Frontend (Terminal 2)

Open a **second terminal** in the repository root and start the web client:

```bash
cd frontend
npm install
npm run dev
```

Then open your browser and visit:

**`http://localhost:5173`**

---

## How to Use & Test the App (Start Here!)

> ### Important: Register an Account First!
> Shop Tycoon is a **multi-user application**. All gameplay pages require authentication — opening `http://localhost:5173` while signed out automatically redirects you to **`/login`**.
>
> There is **no pre-created default user**. To start playing, you need to register your own account first!

### 1. Create Your Account (`/register`)

1. On the Sign In screen, click **"Create an account"** (or go straight to `http://localhost:5173/register`).
2. Complete the **Create Your Empire** form:
   - **Email Address:** enter any standard email address, such as `owner@shoptycoon.com`
     *(Note: RFC-reserved test domains like `.test` or `.local` are rejected by the email validator — use a standard domain like `.com`, `.app`, or a normal email format.)*
   - **Password:** choose a password of at least **8 characters**, such as `ShopTycoon123!`
   - **Confirm Password:** re-enter the exact same password
3. Click **Start Playing**.

**What happens automatically:**
- Your password is hashed with **Argon2**, and your session is protected by `HttpOnly` JWT cookies plus a CSRF token.
- The backend atomically creates your private **BusinessState**, your first store (**Sunrise Corner Stall**), `$1,500.00` in starting capital, and an initial delivery of stock so you can start selling right away.
- You are taken directly to **`/dashboard`**.

---

### 2. 5-Minute Interactive Walkthrough (Try Every Feature)

Work through these 7 steps in your browser to explore how all the pieces fit together:

| Step | Page (Route) | What to Do | What You Will See |
|---|---|---|---|
| **1** | **Dashboard** (`/dashboard`) | Click **Simulate 3 Days** (try entering a seed such as `42`). | Customers visit your stall, real sales take place, daily revenue and profit charts fill in, and your cash balance updates live. |
| **2** | **Store World** (`/stores`) | Click any colored shelf zone (`BEVERAGES`, `BAKERY`, `SNACKS`) inside the isometric SVG store. | A live shelf inspector opens with current PostgreSQL stock counts along with quick **Restock** and **Sell** shortcuts. |
| **3** | **Suppliers** (`/purchases`) | Add several products to your wholesale cart and click **Confirm & Receive Delivery**. | Cash goes down while **Inventory Value** goes up — notice on Finance that Net Profit does **not** falsely drop! Try ordering more than your cash allows to see an atomic rollback (`INSUFFICIENT_FUNDS`). |
| **4** | **Sales & Sim** (`/sales`) | Put together a customer basket on the POS register and click **Complete Customer Sale**. | Stock drops under `SELECT ... FOR UPDATE` locks, revenue rises, and historical COGS is locked in. Try selling more units than you have in stock to see atomic `409 Conflict` protection in action. |
| **5** | **Finance** (`/finance`) | Click **Take Owner Payout** to withdraw `$100.00`, then review the **6-Point Reconciliation Audit**. | Cash decreases by `$100`, **Net Profit remains unchanged**, and all 6 accounting checks display **ALL CHECKS PASSED**. |
| **6** | **Automation** (`/automation`) | Create a rule (for example, *if stock < 15, reorder 25*) and click **Run Rules Check Now**. | Low-stock items are reordered automatically through `PurchaseService`, while orders you cannot afford are cleanly recorded as `FAILED` with the exact reason. |
| **7** | **Demand & Growth** (`/demand`, `/growth`) | Click **Adapt Forecasts Now** on Demand, then follow milestones on **Growth** until you unlock **Neighborhood Shop** and **Retail Chain** (multi-store branches!). | Exponential smoothing updates *future* demand forecasts without changing past sales; Stage 3 lets you run up to 5 independent stores. |

### 3. Testing the API Directly in Swagger UI (`/docs`)

1. Open `http://127.0.0.1:8000/docs`.
2. Call `POST /api/v1/auth/register` (or `/api/v1/auth/login`) and copy the `access_token` from the response.
3. Click the green **Authorize** button in the top-right corner, paste your `access_token`, and click **Authorize**.
4. You can now call and test any protected `/api/v1/*` endpoint directly from Swagger!

---

## Screenshots

| Command Center Dashboard (`/dashboard`) | Interactive Evolving Store World (`/stores`) |
|---|---|
| ![Dashboard](screenshots/01_dashboard.png) | ![Store World](screenshots/02_store_world.png) |

| Wholesale Supplier Market (`/purchases`) | Finance & 6-Point Reconciliation Audit (`/finance`) |
|---|---|
| ![Suppliers Market](screenshots/03_suppliers_market.png) | ![Finance & Reconciliation](screenshots/04_finance_reconciliation.png) |

| Operations Audit Log (`/operations`) | Auto-Reorder Automation (`/automation`) |
|---|---|
| ![Operations Log](screenshots/05_operations_log.png) | ![Automation](screenshots/06_automation.png) |

| Demand Forecast Adaptation (`/demand`) | Business Growth & Multi-Store (`/growth`) |
|---|---|
| ![Demand Adaptation](screenshots/07_demand_adaptation.png) | ![Business Growth](screenshots/08_business_growth.png) |

<details>
<summary><strong>View Mobile Responsive Dashboard Screenshot</strong></summary>
<br />

![Mobile Dashboard](screenshots/09_mobile_dashboard.png)

</details>

---

## Key Features

- **Multi-User Authentication & Data Isolation:** Uses Argon2 (`pwdlib[argon2]`), signed JWT access and refresh tokens (`PyJWT`) stored in `HttpOnly` cookies, Double-Submit Cookie CSRF protection (`csrf_token` + `X-CSRF-Token`), refresh token rotation with reuse detection, automatic silent refresh on `401`, and strict `owner_id` scoping on every backend endpoint (zero IDOR).
- **Exact Financial Accounting (`Decimal` / `NUMERIC`):** Clearly separates Cash Flow (`SUM(finance_transactions.amount)`) from Accrual P&L (`Gross Profit = Revenue - COGS`, `Net Profit = Gross Profit - OpEx`), applies `NUMERIC(12, 4)` weighted average cost with immutable `unit_cost_snapshot`, keeps Owner Withdrawals separate from Net Profit, and validates everything via a 6-point audit.
- **Pessimistic Row Locking (`SELECT ... FOR UPDATE`):** `SalesService.execute_sale` locks `inventories` rows in strict `product_id ASC` order to prevent overselling and deadlocks under concurrent requests (returning `409 Conflict` when stock is short); `PurchaseService` and `FinanceService` lock the `stores` row to serialize cash balance checks.
- **Fully Async Backend:** Built on `create_async_engine`, `AsyncSession`, async `psycopg 3`, async FastAPI routes and services, and async Alembic (`run_sync`).
- **Interactive Evolving Store World:** An isometric SVG store (`StoreWorldCanvas`) that visually upgrades across Stage 1 (Street Stall), Stage 2 (Neighborhood Shop), and Stage 3 (Retail Chain Flagship) with live shelf stock, storage boxes, low-stock strips, and animated shoppers.
- **Reproducible Simulation, Automation & Demand Adaptation:** Offers seed-deterministic daily customer simulation (`random.Random(seed)`), SAVEPOINT-isolated auto-reordering through `PurchaseService`, and transparent exponential smoothing (`D_new = alpha * A + (1 - alpha) * D_old`) with a non-destructive reset option.
- **Modern Frontend Architecture:** Combines React Router DOM v6 (`ProtectedRoute`, `/stores/:storeId`, full cache clearing on logout) with a centralized `queryKeys.ts` registry and targeted TanStack Query invalidation.

---

## Tech Stack & Project Structure

| Layer | Technologies |
|---|---|
| **Backend** | Python 3.12+, Async FastAPI, Async SQLAlchemy 2.x, `psycopg 3`, Pydantic v2, Async Alembic, `pwdlib[argon2]`, `PyJWT`, `Decimal` |
| **Database** | PostgreSQL 16 (local Docker with persistent volume `shop_tycoon_pgdata` + Neon Cloud ready) |
| **Frontend** | React 18, TypeScript 5 (`strict`), Vite 6, React Router DOM v6, Tailwind CSS v4, TanStack Query v5, Recharts, Lucide React |
| **Testing** | Pytest, `pytest-asyncio`, `httpx.AsyncClient` (`ASGITransport`) against isolated PostgreSQL (`shop_tycoon_test`) |

<details>
<summary><strong>Expand Full Project Directory Structure</strong></summary>

### Frontend (`frontend/`)
```text
frontend/
├── index.html
├── package.json
├── tsconfig.json / tsconfig.app.json / tsconfig.node.json
├── vite.config.ts
└── src/
    ├── main.tsx                       # React 18 root entrypoint
    ├── App.tsx                        # Providers + React Router DOM routes
    ├── components/
    │   ├── auth/AuthProvider.tsx      # Session state, login/register/logout + queryClient.clear()
    │   ├── auth/ProtectedRoute.tsx    # Route guard redirecting signed-out users to /login
    │   ├── common/ToastProvider.tsx   # Global toast notifications
    │   ├── layout/AppLayout.tsx       # NavLink sidebar, store scope selector, <Outlet />
    │   ├── store/StoreWorldCanvas.tsx # Interactive isometric SVG store
    │   └── ui/ui.tsx                  # Card, KpiCard, Badge, Modal, ConfirmDialog, PaginationBar
    ├── pages/                         # LoginPage, RegisterPage + 10 protected gameplay pages
    ├── hooks/queryKeys.ts             # Centralized TanStack Query key registry
    ├── hooks/useShopData.ts           # Targeted TanStack Query hooks & mutations
    ├── services/api.ts                # Cookie + CSRF REST client with silent 401 refresh
    ├── types/api.ts                   # Shared TypeScript API contracts
    └── utils/format.ts                # Currency, date, and label formatters
```

### Backend (`backend/`)
```text
backend/
├── alembic.ini & alembic/             # Async PostgreSQL schema migrations (run_sync)
├── Dockerfile
├── pytest.ini                         # pytest-asyncio auto config
├── requirements.txt
├── run.py                             # Cross-platform Uvicorn runner (SelectorEventLoop on Windows)
├── .env.example
├── scripts/
│   ├── claim_legacy_data.py           # Admin CLI to assign pre-auth rows (owner_id IS NULL)
│   └── migrate_sqlite_to_postgres.py  # Safe legacy SQLite → PostgreSQL data migration script
├── tests/                             # 22 async PostgreSQL tests (auth, isolation, concurrency, commerce)
└── app/
    ├── main.py                        # Async FastAPI app + lifespan DB/Alembic checks + engine disposal
    ├── api/                           # auth.py, deps.py, catalog.py, operations_finance.py, gameplay.py
    ├── core/                          # config.py, security.py, decimal_utils.py, exceptions.py, loop.py
    ├── database/                      # session.py (AsyncEngine/AsyncSession), seed.py
    ├── models/                        # entities.py (15 SQLAlchemy 2.x ORM models)
    ├── schemas/                       # Pydantic v2 schemas (auth, store, product, operations, finance, gameplay)
    └── services/                      # 9 async business services with SELECT FOR UPDATE locking
```

</details>

---

## Running Automated Tests

All **22 async backend tests** run against an isolated PostgreSQL database (`shop_tycoon_test`, created and migrated via Alembic automatically), leaving your main `shop_tycoon` database untouched.

```bash
# Backend async test suite (auth, CSRF, IDOR isolation, SELECT FOR UPDATE races, accounting, gameplay)
cd backend
pytest -v                       # Windows without activated venv: .\.venv\Scripts\pytest.exe -v

# Frontend strict TypeScript check & production build
cd ../frontend
npx tsc -b
npm run build
```

---

## Stopping & Restarting Safely

```bash
# Stop PostgreSQL container safely (ALL data is preserved in Docker volume shop_tycoon_pgdata)
docker compose down

# Start it back up anytime
docker compose up -d db
```

> **Warning:** Avoid running `docker compose down -v` unless you intentionally want to wipe the `shop_tycoon_pgdata` volume and permanently delete all stored accounts and game data.

*(Optional: you can also run the backend container inside Docker with `docker compose --profile full up -d --build`.)*

---

## Connecting to Neon Cloud PostgreSQL

You can switch from local Docker PostgreSQL to serverless **Neon PostgreSQL** purely through `backend/.env` with zero code changes:

1. Create a free project in the [Neon Console](https://console.neon.tech).
2. Add both connection strings to `backend/.env`:
   ```env
   # Pooled endpoint (-pooler) for application traffic
   DATABASE_URL=postgresql+psycopg://<user>:<password>@<endpoint>-pooler.<region>.aws.neon.tech/<dbname>?sslmode=require

   # Direct endpoint (no -pooler) for Alembic DDL migrations
   DATABASE_URL_UNPOOLED=postgresql+psycopg://<user>:<password>@<endpoint>.<region>.aws.neon.tech/<dbname>?sslmode=require

   JWT_SECRET_KEY=<your-strong-32+-char-random-secret>
   COOKIE_SECURE=true
   APP_ENV=production
   DEBUG=false
   ```
   *(Standard `postgresql://` URLs copied from Neon are automatically normalized to `postgresql+psycopg://` with `sslmode=require`.)*
3. Run `cd backend && alembic upgrade head`, then start the backend server.

<details>
<summary><strong>Optional: Claim Pre-Auth Legacy Data or Migrate Legacy SQLite</strong></summary>

If you are upgrading from an older single-tenant database with rows where `owner_id IS NULL`, register your account first and then assign those legacy rows safely:

```bash
cd backend
python scripts/claim_legacy_data.py --email owner@shoptycoon.com --dry-run
python scripts/claim_legacy_data.py --email owner@shoptycoon.com
```

If you are migrating data from an older `backend/shop_tycoon.db` SQLite file:

```bash
cd backend
python scripts/migrate_sqlite_to_postgres.py --dry-run
python scripts/migrate_sqlite_to_postgres.py
```

</details>

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Cannot sign in when opening `localhost:5173` | No default account exists yet (multi-user auth). | Click **Create an account** (`/register`), enter a standard email (e.g. `owner@shoptycoon.com`) and a password of 8+ characters, and click **Start Playing**. |
| Email validation error (`422`) on `/register` | Reserved RFC domains like `.test` or `.local` are rejected by `email-validator`. | Use a standard domain such as `owner@shoptycoon.com` or `player@example.com`. |
| `Psycopg cannot use the 'ProactorEventLoop'` on Windows | Running `uvicorn` CLI directly on Windows uses `ProactorEventLoop`, which async `psycopg 3` does not support. | Start the backend with `python run.py --host 127.0.0.1 --port 8000 --reload`. |
| `FATAL: password authentication failed` on `localhost:5432` | A native PostgreSQL service on your machine is already using port `5432`. | Set `POSTGRES_PORT=5433` in the root `.env`, run `docker compose up -d db`, and update the port to `5433` in `backend/.env`. |
| `Unable to connect to PostgreSQL` at startup | The Docker PostgreSQL container is stopped or `backend/.env` is missing. | Run `docker compose up -d db` and verify that `docker compose ps` shows `(healthy)`. |
| `PostgreSQL schema is missing required tables` | Alembic migrations have not been applied yet. | Run `cd backend && alembic upgrade head`. |
| `403 Forbidden` on `POST`/`PATCH`/`DELETE` in API tools | Cookie-authenticated mutating requests require `X-CSRF-Token` matching `csrf_token`. | Use the frontend web app (which handles CSRF automatically) or use `Authorization: Bearer <access_token>` in Swagger `/docs`. |
| Neon Alembic migration fails on `-pooler` | PgBouncer transaction pooling conflicts with Alembic DDL locks. | Set `DATABASE_URL_UNPOOLED` to Neon's direct (non-`-pooler`) endpoint in `backend/.env`. |

---

## Quick Guides (Repository Root)

- **[Live Demo on Vercel](https://shop-tycoon-cufmbb3qz-nikas-projects-d0d958bd.vercel.app/)** — Try the deployed app in your browser right now
- [`QUICK_START.md`](QUICK_START.md) — Local setup in 3 minutes (Docker PostgreSQL 16, Windows & macOS/Linux, tests)
- [`WALKTHROUGH.md`](WALKTHROUGH.md) — First-time account registration & 5-minute interactive feature tour
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — System architecture diagram, accounting formulas, row locking & directory layout
- [`DEPLOYMENT.md`](DEPLOYMENT.md) — Vercel + Render + Neon Cloud PostgreSQL deployment & environment variables
- [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) — Quick fixes for common setup, auth, CORS & PostgreSQL issues

