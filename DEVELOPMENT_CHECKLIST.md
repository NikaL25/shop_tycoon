# Development Checklist — Shop Tycoon

## Phase 1: Analysis & Planning
- [x] Inspect workspace and source requirements (`тестовое_задание.txt`, `details.txt`, `visual_example/`)
- [x] Create `PROJECT_PLAN.md`
- [x] Create `docs/ARCHITECTURE.md` (with Mermaid diagrams)
- [x] Create `docs/DATABASE_DESIGN.md` (with ER diagram and financial model)
- [x] Create `DEVELOPMENT_CHECKLIST.md`
- [x] Initialize Git repository and `.gitignore`

## Phase 2: Database & Migrations
- [x] Backend folder structure (`api`, `core`, `database`, `models`, `schemas`, `services`)
- [x] SQLAlchemy 2.x ORM models with FKs, indexes, unique & CHECK constraints
- [x] Alembic configuration and initial migration (`alembic upgrade head`)
- [x] Reproducible seed data (starter Street Stall, suppliers, products, inventory, demand profiles, initial capital ledger)

## Phase 3: Core Backend & REST API
- [x] Centralized error handling and `Decimal` serialization
- [x] Stores, Products, Suppliers, and Inventory endpoints (search, filter, sort, pagination)
- [x] `PurchaseService` (atomic transaction, balance check, weighted avg cost, snapshots)
- [x] `SalesService` (atomic transaction, multi-item stock check, COGS snapshot, no partial commits)
- [x] `FinanceService` (cash balance, revenue, COGS, gross profit, operating expenses, net profit, inventory value, owner withdrawals, 6-point reconciliation)
- [x] Operations Log API with full item/stock/balance detail

## Phase 4: Game Mechanics Backend
- [x] `SimulationService` (reproducible seed, customer generation, uses `SalesService`, missed demand tracking, daily rent, day limits)
- [x] `AutomationService` (CRUD rules, check & execute via `PurchaseService`, `EXECUTED`/`FAILED` logging, anti-duplicate guard)
- [x] `DemandAdaptationService` (exponential smoothing `alpha=0.30`, DB persistence, adaptation logs, non-destructive reset, historical ops immutable)
- [x] `ProgressionService` (Street Stall -> Neighborhood Shop -> Retail Chain, unlock conditions, opening additional stores with isolated data)

## Phase 5: Backend Automated Tests (Pytest)
- [x] Isolated test database fixture (`tmp_path` SQLite)
- [x] Purchase, Sale, Insufficient Funds, Insufficient Stock, Multi-item Atomicity tests
- [x] Finance calculation, Operating Expense, Owner Withdrawal, Financial Reconciliation tests
- [x] Simulation & Seed Reproducibility tests
- [x] Automation execution & Insufficient Funds failure log tests
- [x] Demand Adaptation & Reset (preserving history) tests
- [x] Multi-store isolation, Filtering, Persistence across restart, and Business Progression tests

## Phase 6 & 7: Frontend UI, API Integration & Demo
- [x] Vite + React + TypeScript + Tailwind + TanStack Query + Recharts + Lucide setup
- [x] Clear B1–B2 English UI throughout the entire web app
- [x] Visual interactive Isometric Store World (evolves Kiosk -> Shop -> Retail Chain, live shelves & animated shoppers)
- [x] Dashboard (KPIs, charts, quick simulation, recent events, progression bar)
- [x] Store World, Inventory, Suppliers & Market Cart, Sales POS, Finance & Reconciliation, Operations Log, Automation, Demand Adaptation, Business Growth pages
- [x] Search, filters, sorting, pagination, operation detail modal, confirmation dialogs, toast notifications
- [x] Responsive desktop and mobile layouts (verified via screenshots)
- [x] Reproducible `scripts/demo.py` walkthrough script

## Phase 8 & 9: QA, Screenshots, Documentation & Final Audit
- [x] Live verification of running backend + frontend (`scripts/demo.py` + OpenAPI + headless Chrome renders)
- [x] Capture 9 UI screenshots into `screenshots/` (desktop & mobile) and fix visual issues caught in review
- [x] Verify state persistence across backend restart
- [x] Write `README.md`
- [x] Write `docs/DEVELOPMENT_GUIDE.md` (Middle-level dual technical + plain-language guide with real code snippets)
- [x] Write `docs/AI_DEVELOPMENT_LOG.md`
- [x] Complete Senior Developer Final Audit & verify clean Git history
