# Project Plan — Shop Tycoon: From Stall to Retail Chain

## 1. Requirements Analysis

> **Note on source documents:** `СНАЧАЛА_ПРОЧИТАЙТЕ.md` is not present in the workspace. All employer and product requirements were analyzed directly from `тестовое_задание.txt`, `details.txt`, the visual prototypes in `visual_example/`, and the master specification.

### Functional Requirements
1. **Store & Product Catalog:** Manage stores (starting with a Street Stall, scaling to a Neighborhood Shop and multi-branch Retail Chain), suppliers, and products with purchase/selling prices and categories.
2. **Inventory Management:** Track per-store stock levels and weighted average unit cost without negative quantities or duplicate `(store_id, product_id)` rows.
3. **Purchases & Sales (Transactional):** Atomic multi-item purchases and sales. Insufficient funds abort purchases with clear error reasons; insufficient stock aborts sales completely (no partial execution).
4. **Financial Accounting & Reconciliation:**
   - Separate cash flow from profit.
   - Cash balance derived from `finance_transactions`: `Initial Capital + Sales Inflows - Purchase Payments - Operating Expenses - Owner Withdrawals`.
   - Accrual P&L: `Gross Profit = Revenue - COGS`, `Net Profit = Gross Profit - Operating Expenses`.
   - Owner withdrawals tracked separately and excluded from business expenses/net profit.
   - Automated financial reconciliation verifying ledger consistency, inventory valuation, balance sheet identity (`Cash + Inventory = Initial Capital + Net Profit - Owner Withdrawals`), and absence of negative stock.
5. **Operation History & Traceability:** Every operation stores type, store, items, quantities, price/cost snapshots, total amount, balance before/after, and stock before/after. Searchable, filterable, sortable, and paginated tables.
6. **Game Day Simulation:** Reproducible (seed-based) multi-day traffic generation creating real sales via `SalesService`, tracking customers, successful sales, missed demand, daily rent/operating costs, and daily summaries.
7. **Inventory Automation:** Configurable rules (`minimum_quantity`, `reorder_quantity`, active toggle) that execute real purchases through `PurchaseService`, log `EXECUTED`/`FAILED` outcomes with clear reasons, and guard against duplicate triggers per check cycle.
8. **Demand Adaptation (Exponential Smoothing):** `D_new = alpha * A + (1 - alpha) * D_old` (`alpha = 0.3` default), clamped to safe bounds, stored in DB with full adaptation history log, affecting only future simulated days without altering historical operations, plus non-destructive reset to baseline.
9. **Business Progression:** 3 stages (`Street Stall` -> `Neighborhood Shop` -> `Retail Chain`) with transparent unlock conditions, visible perks, and multi-store management in Stage 3.
10. **Visual Game Interface (B1–B2 English):** Interactive dark-slate tycoon UI combining an evolving isometric SVG store world (live shelves, customers, stage upgrades), financial command dashboard, visual supplier market terminal, and responsive mobile/desktop layouts.

### Non-Functional Requirements
- **Zero paid dependencies:** Runs locally with Python 3.12+ (SQLite) and Node.js (Vite/React).
- **Financial precision:** `Decimal` / `Numeric` everywhere on backend; zero `float` math for money; all business calculations centralized in backend services.
- **Data integrity:** Foreign keys, unique constraints, CHECK constraints, DB transactions, Alembic migrations, persistent storage across restarts.
- **Error handling:** Centralized FastAPI exception handlers returning clean JSON without leaking internal stack traces or DB internals.
- **Testability & Explainability:** Automated Pytest suite on isolated test DB + comprehensive `DEVELOPMENT_GUIDE.md` and reproducible 3–5 minute demo script.

---

## 2. Development Phases, Dependencies & Readiness Criteria

| Phase | Scope | Depends On | Readiness Criteria |
|---|---|---|---|
| **Phase 1: Analysis & Architecture** | Requirements review, `PROJECT_PLAN.md`, `docs/ARCHITECTURE.md`, `docs/DATABASE_DESIGN.md`, `DEVELOPMENT_CHECKLIST.md`, Git init | Source specs | All planning & architecture docs created and committed |
| **Phase 2: Project Structure & DB** | Backend/frontend scaffolds, SQLAlchemy 2.x models, Alembic setup & initial migration, seed logic | Phase 1 | `alembic upgrade head` creates clean SQLite schema with all constraints |
| **Phase 3: Core Backend & REST API** | Stores, Products, Suppliers, Inventory, PurchaseService, SalesService, FinanceService (incl. withdrawals & reconciliation), Operations API | Phase 2 | All core CRUD, purchase, sale, withdrawal, and reconciliation endpoints work with strict `Decimal` math |
| **Phase 4: Game Mechanics Backend** | SimulationService (seeded), AutomationService, DemandAdaptationService, ProgressionService, multi-store creation | Phase 3 | End-to-end simulation, rule execution, demand adaptation/reset, and stage upgrades verified |
| **Phase 5: Backend Testing (Pytest)** | Isolated SQLite test DB suite covering purchases, sales, atomicity, insufficient funds/stock, reconciliation, simulation seed, automation, adaptation, reset, multi-store, progression | Phase 4 | 100% Pytest pass rate with no warnings on critical paths |
| **Phase 6: Frontend Design & World** | React + TS + Tailwind + TanStack Query + Recharts + Lucide; dark tycoon theme; interactive evolving Isometric Store Canvas; all 10 screens in clear B1–B2 English | Phase 3 | TypeScript compiles cleanly (`tsc --noEmit` & `vite build`) |
| **Phase 7: Full API Integration & Demo** | Wire all screens to live API, search/filter/sort/pagination, confirmations, toast feedback, `scripts/demo.py` | Phase 5, 6 | Every button performs real backend mutations and updates UI cache cleanly |
| **Phase 8: Live QA & Screenshots** | Run live backend + frontend, test desktop & mobile views in browser, verify full demo flow, capture screenshots | Phase 7 | Zero console/network errors; persistence after restart verified; screenshots saved |
| **Phase 9: Docs, AI Log & Final Audit** | `README.md`, `docs/DEVELOPMENT_GUIDE.md`, `docs/AI_DEVELOPMENT_LOG.md`, Senior audit checklist | Phase 8 | All docs match real code; all checklist items green; clean Git history |

---

## 3. Technical Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Floating-point rounding drift in financial totals | High (reconciliation fails) | Strictly use Python `Decimal` and SQLAlchemy `Numeric(12, 2)` / `Numeric(12, 4)` with `ROUND_HALF_UP`; enforce balance-sheet reconciliation test |
| Partial commits on multi-item sales or purchases | High (corrupted stock/balance) | Wrap every service mutation in a single DB transaction (`with db.begin_nested()` / atomic commit-or-rollback) and write explicit atomicity tests |
| SQLite foreign key enforcement disabled by default | Medium (orphan rows) | Enable `PRAGMA foreign_keys=ON` on every SQLite connection via SQLAlchemy `connect` event listener |
| Automation infinite loop / double ordering | Medium (drained balance) | Guard per-run deduplication by `(store_id, product_id)` and verify current live stock before invoking `PurchaseService` |
| Past operations changing when prices or demand change | High (broken audit history) | Snapshot `unit_price`, `unit_cost_snapshot`, `stock_before/after`, and `balance_before/after` on every operation; demand adaptation only reads past sales and writes new forecast |
| UI language complexity | Low-Medium | Keep all UI copy, tooltips, errors, and labels in plain B1–B2 English |
