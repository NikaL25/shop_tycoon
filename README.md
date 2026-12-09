# Shop Tycoon — From Stall to Retail Chain

Full-stack retail management simulator built from scratch with **Python 3.12+ / FastAPI / SQLAlchemy 2.x / SQLite** on the backend and **React / TypeScript / Vite / Tailwind CSS / TanStack Query / Recharts** on the frontend.

The player starts with a small **Street Stall**, manages wholesale deliveries, customer sales, cash flow, accrual profit, automated restocking rules, and statistical demand forecasting, then expands into a **Neighborhood Shop** and a multi-branch **Retail Chain**.

> **UI Language:** The web application interface is written in clear, friendly English (B1–B2 level). Technical architecture and interview preparation guides are located in [`docs/`](docs/).

---

## Key Features

- **Interactive Evolving Store World:** Isometric SVG store scene that physically transforms across Stage 1 (Street Stall), Stage 2 (Neighborhood Shop), and Stage 3 (Retail Chain Flagship), displaying live shelf quantities, low-stock warnings, storage room pallets, and animated shoppers.
- **Exact Financial Accounting (`Decimal`):**
  - Strictly separates **Cash Flow** from **Accrual Profit (P&L)**.
  - Purchasing inventory moves cash into Inventory Value (asset swap, not an immediate loss); **Cost of Goods Sold (COGS)** is recorded only when items are sold using immutable historical `unit_cost_snapshot` values.
  - **Owner Withdrawals** are tracked as a separate ledger transaction and never reduce Net Profit.
  - **6-Point Live Financial Reconciliation Audit** verifies Initial Capital, Cash Ledger Sum, Sales Revenue vs Line Items, COGS Integrity, Zero Negative Stock, and the Accounting Equation (`Cash + Inventory = Initial Capital + Net Profit - Owner Withdrawals`).
- **Atomic Purchases & Sales:** Multi-item purchases and sales run inside database transactions. Insufficient funds abort purchases cleanly; insufficient stock on any single item aborts the entire sale with zero partial mutations.
- **Reproducible Game Day Simulation:** Seed-based customer traffic generator routing every simulated purchase through `SalesService` (never bypassing business logic) and charging daily store operating costs safely.
- **Auto-Reorder Automation:** Configurable low-stock rules (`stock < minimum_quantity → reorder_quantity`) that execute real purchases through `PurchaseService`, guard against duplicate triggers, and log `EXECUTED` / `FAILED` outcomes with exact failure reasons.
- **Transparent Demand Adaptation:** Exponential smoothing (`D_new = alpha * A + (1 - alpha) * D_old`, default `alpha = 0.30`) persisted in the database with full history and non-destructive reset to baseline. Historical sales are never altered.
- **Multi-Store Progression:** Unlock up to 5 independent branches in Stage 3, each with isolated cash balance, inventory, operations, automation rules, and demand profiles, plus combined Network Analytics.

---

## Screenshots

| Command Center Dashboard | Interactive Store World (Lvl 2 Shop) |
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

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2.x, Pydantic v2, Alembic, SQLite, Pytest, `Decimal`
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS v4, TanStack Query v5, Recharts, Lucide React
- **API Documentation:** Built-in Swagger UI (`/docs`) and OpenAPI 3.1 (`/openapi.json`)
- **External Services:** None required. Runs 100% locally for free with zero Docker or paid cloud dependencies.

---

## Prerequisites

- **Python** 3.12+ (tested on Python 3.13)
- **Node.js** 20+ & **npm** 10+
- **Git**

---

## Quick Start (Installation & Running)

### 1. Backend Setup & Database Migrations

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Apply Alembic migrations (creates shop_tycoon.db)
alembic upgrade head

# Start FastAPI server (seeds initial Sunrise Corner Stall automatically on first launch)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API Base URL: `http://127.0.0.1:8000/api/v1`
- Swagger UI: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

- Web App URL: `http://127.0.0.1:5173`

*(The Vite dev server proxies `/api/*` requests directly to `http://127.0.0.1:8000`.)*

---

## Running Automated Tests

All backend tests run against an isolated temporary SQLite database per test (`tmp_path`) and never touch your local game database:

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v       # macOS/Linux: pytest -v
```

Test coverage includes purchases, sales, insufficient funds rollback, multi-item sale atomicity, COGS snapshot immutability, owner withdrawal separation, 6-point financial reconciliation, seeded simulation reproducibility, automation execution & failure logs, demand adaptation & non-destructive reset, persistence across restarts, search/filter/sort/pagination, business progression, and multi-store isolation.

---

## 3–5 Minute Demo Walkthrough

You can explore the app directly in the browser or run the reproducible walkthrough script against a running backend:

```powershell
# With backend running on http://127.0.0.1:8000:
.\backend\.venv\Scripts\python.exe scripts\demo.py
```

### Manual Verification Steps in the UI
1. **Launch & Starting Capital:** Open `http://127.0.0.1:5173` — see **Sunrise Corner Stall**, initial capital `$1,500.00`, starter stock, and live visual shelves.
2. **Receive Delivery:** Open **Suppliers**, add `+10` Artisan Coffee and `+10` Crispy Potato Chips, click **Confirm & Receive Delivery** — watch cash decrease and stock increase immediately.
3. **Direct Sale:** Open **Sales & Sim**, add items to the customer basket, and complete a sale (also try ordering more than available stock to observe the atomic stock guard).
4. **Configure Automation:** Open **Automation**, create a rule (`Artisan Coffee < 15 → reorder 30`), and test **Run Rules Check Now**.
5. **Simulate Multiple Days:** On **Dashboard** or **Sales & Sim**, enter seed `2026` and simulate `5` days — observe visitors, sales, missed demand, daily rent, and automatic restocking.
6. **Adapt Demand:** Open **Demand**, click **Adapt Forecasts Now** (`alpha = 0.30`), inspect the baseline vs adapted bar chart and reason log, then optionally test **Reset Baseline** (past sales remain untouched).
7. **Finance & Reconciliation:** Open **Finance**, click **Take Owner Payout** (`$50.00`), verify Owner Withdrawals appear separately from Net Profit, and inspect the **Financial Reconciliation Audit** (`ALL CHECKS PASSED`).
8. **Grow Business:** Open **Growth**, click **Upgrade to Neighborhood Shop**, then continue to **Retail Chain** to open independent store branches and compare them in **Retail Network Analytics**.
9. **Verify Persistence:** Restart the `uvicorn` process and refresh the browser — all stores, balances, stock, rules, and operations remain intact.

---

## Architecture & Project Documentation

- [`PROJECT_PLAN.md`](PROJECT_PLAN.md) — Requirements analysis, phases, readiness criteria, and technical risks.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Layered system architecture with Mermaid flowcharts (overview, API flow, purchase flow, sale flow, demand adaptation).
- [`docs/DATABASE_DESIGN.md`](docs/DATABASE_DESIGN.md) — Relational ER diagram, constraints, indexes, and accounting equations.
- [`docs/DEVELOPMENT_GUIDE.md`](docs/DEVELOPMENT_GUIDE.md) — In-depth Middle-level developer guide explaining every architectural and coding decision in both plain language and technical depth with real snippets from this codebase.
- [`docs/AI_DEVELOPMENT_LOG.md`](docs/AI_DEVELOPMENT_LOG.md) — Honest record of AI-assisted development workflow and transcript references.
- [`DEVELOPMENT_CHECKLIST.md`](DEVELOPMENT_CHECKLIST.md) — Verification checklist across all 12 project stages.

---

## Known Limitations

- **Single-user local session:** No authentication/multi-tenant user login layer (intentionally omitted to keep local review friction-free).
- **SQLite concurrency:** SQLite is ideal for local single-user or low-concurrency setups; high-concurrency production deployment should switch `DATABASE_URL` to PostgreSQL (supported cleanly by SQLAlchemy 2.x + Alembic with minimal config changes).
- **Demand forecasting scope:** Uses deterministic exponential smoothing (transparent statistical method, not an ML/AI demand predictor) without seasonal calendar effects.
