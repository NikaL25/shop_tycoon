# Development Checklist — Shop Tycoon

## Phase 1: Analysis & Planning
- [x] Inspect workspace and source requirements (`тестовое_задание.txt`, `details.txt`, `visual_example/`)
- [x] Create `PROJECT_PLAN.md`
- [x] Create `docs/ARCHITECTURE.md` (with Mermaid diagrams)
- [x] Create `docs/DATABASE_DESIGN.md` (with ER diagram and financial model)
- [x] Create `DEVELOPMENT_CHECKLIST.md`
- [ ] Initialize Git repository and `.gitignore`

## Phase 2: Database & Migrations
- [ ] Backend folder structure (`api`, `core`, `database`, `models`, `schemas`, `services`)
- [ ] SQLAlchemy 2.x ORM models with FKs, indexes, unique & CHECK constraints
- [ ] Alembic configuration and initial migration (`alembic upgrade head`)
- [ ] Reproducible seed data (starter Street Stall, suppliers, products, inventory, demand profiles, initial capital ledger)

## Phase 3: Core Backend & REST API
- [ ] Centralized error handling and `Decimal` serialization
- [ ] Stores & Products & Suppliers & Inventory endpoints (search, filter, sort, pagination)
- [ ] `PurchaseService` (atomic transaction, balance check, weighted avg cost, snapshots)
- [ ] `SalesService` (atomic transaction, multi-item stock check, COGS snapshot, no partial commits)
- [ ] `FinanceService` (cash balance, revenue, COGS, gross profit, operating expenses, net profit, inventory value, owner withdrawals, full reconciliation)
- [ ] Operations Log API with full item/stock/balance detail

## Phase 4: Game Mechanics Backend
- [ ] `SimulationService` (reproducible seed, customer generation, uses `SalesService`, missed demand tracking, daily rent, day limits)
- [ ] `AutomationService` (CRUD rules, check & execute via `PurchaseService`, `EXECUTED`/`FAILED` logging, anti-duplicate guard)
- [ ] `DemandAdaptationService` (exponential smoothing `alpha=0.3`, DB persistence, adaptation logs, non-destructive reset, historical ops immutable)
- [ ] `ProgressionService` (Street Stall -> Neighborhood Shop -> Retail Chain, unlock conditions, opening additional stores with isolated data)

## Phase 5: Backend Automated Tests (Pytest)
- [ ] Isolated test database fixture
- [ ] Purchase, Sale, Insufficient Funds, Insufficient Stock, Multi-item Atomicity tests
- [ ] Finance calculation, Owner Withdrawal, Financial Reconciliation tests
- [ ] Simulation & Seed Reproducibility tests
- [ ] Automation execution & Insufficient Funds failure log tests
- [ ] Demand Adaptation & Reset (preserving history) tests
- [ ] Multi-store isolation, Filtering, Persistence, and Business Progression tests

## Phase 6 & 7: Frontend UI, API Integration & Demo
- [ ] Vite + React + TypeScript + Tailwind + TanStack Query + Recharts + Lucide setup
- [ ] Clear B1–B2 English UI throughout the entire web app
- [ ] Visual interactive Isometric Store World (evolves Kiosk -> Shop -> Retail Chain, live shelves & animated shoppers)
- [ ] Dashboard (KPIs, charts, quick simulation, recent events, progression bar)
- [ ] Store World, Inventory, Suppliers & Market Cart, Sales POS, Finance & Reconciliation, Operations Log, Automation, Demand Adaptation, Business Growth pages
- [ ] Search, filters, sorting, pagination, operation detail modal, confirmation dialogs, toast notifications
- [ ] Responsive desktop and mobile layouts
- [ ] Reproducible `scripts/demo.py` walkthrough script

## Phase 8 & 9: QA, Screenshots, Documentation & Final Audit
- [ ] Live verification of running backend + frontend in browser (desktop & mobile)
- [ ] Capture UI screenshots into `screenshots/`
- [ ] Verify state persistence across backend restart
- [ ] Write `README.md`
- [ ] Write `docs/DEVELOPMENT_GUIDE.md` (Middle-level dual technical + plain-language explanations with real code snippets)
- [ ] Write `docs/AI_DEVELOPMENT_LOG.md`
- [ ] Complete Senior Developer Final Audit & verify Git history
