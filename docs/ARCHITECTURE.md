# System Architecture — Shop Tycoon

## 1. Architectural Overview

Shop Tycoon uses a clean **layered Full-stack architecture**:
- **Frontend (`frontend/`):** Classic Vite + React 18 + TypeScript SPA (`index.html` → `src/main.tsx` → `src/App.tsx` → `components/layout/AppLayout.tsx`). Communicates strictly over HTTP REST JSON via `src/services/api.ts` and TanStack Query — **never connects directly to PostgreSQL**.
- **Backend (`backend/`):** FastAPI routers, Pydantic v2 validation, stateless domain Services, SQLAlchemy 2.x ORM (`psycopg 3`), and Alembic schema migrations.
- **Database:** **PostgreSQL 16** running either locally in **Docker** (with persistent volume `shop_tycoon_pgdata`) or in the cloud via **Neon PostgreSQL** (pooled `DATABASE_URL` for runtime queries, direct `DATABASE_URL_UNPOOLED` for Alembic migrations).

```mermaid
flowchart TD
    User["Player / Reviewer (Browser)"] --> Frontend["Vite + React 18 + TypeScript (src/main.tsx -> src/App.tsx)"]
    Frontend -->|"TanStack Query + Fetch (/api/v1/*)"| API["FastAPI Routers"]
    API --> Schemas["Pydantic v2 Validation"]
    API --> Services["Domain Services Layer"]

    subgraph Services["Domain Services (Business Logic)"]
        PS["PurchaseService"]
        SS["SalesService"]
        FS["FinanceService"]
        SimS["SimulationService"]
        AutoS["AutomationService"]
        DemS["DemandAdaptationService"]
        ProgS["ProgressionService"]
    end

    SimS --> SS
    SimS --> FS
    AutoS --> PS
    PS --> FS
    SS --> FS

    Services --> ORM["SQLAlchemy 2.x Engine (psycopg 3, pool_pre_ping)"]
    ORM -->|"Local Docker (localhost:5432) or Neon Pooled (-pooler + SSL)"| PG[("PostgreSQL 16 Database")]
    Alembic["Alembic Migrations (DATABASE_URL_UNPOOLED)"] --> PG
```

---

## 2. Frontend ↔ Backend Interaction

```mermaid
sequenceDiagram
    participant UI as React UI (AppLayout + Pages + TanStack Query)
    participant API as FastAPI Router (/api/v1/*)
    participant Svc as Domain Service
    participant PG as PostgreSQL 16 (SQLAlchemy + psycopg)

    UI->>API: HTTP Request (JSON via Vite Proxy or VITE_API_BASE_URL)
    API->>API: Validate payload via Pydantic v2
    API->>Svc: Call service with injected SQLAlchemy Session
    Svc->>PG: Begin atomic transaction / SAVEPOINT
    Svc->>PG: Validate state (cash balance / stock quantity)
    alt Validation fails
        Svc-->>API: Raise DomainError (400 / 409)
        API-->>UI: Clean JSON error {code, message, details}
        UI->>UI: Display Toast notification
    else Validation succeeds
        Svc->>PG: Insert Operation + Items + FinanceTransaction + Update Inventory
        Svc->>PG: Commit transaction
        Svc-->>API: Return typed response
        API-->>UI: 200 / 201 JSON
        UI->>UI: Invalidate TanStack Query cache
    end
```

---

## 3. Purchase Flow

```mermaid
flowchart LR
    Req["Purchase Request (store, items)"] --> CheckStore["Verify active store & products"]
    CheckStore --> Calc["Calculate total with Decimal"]
    Calc --> CheckCash{"Cash Balance >= Total?"}
    CheckCash -- No --> Err["Rollback & Return 400 Insufficient Funds"]
    CheckCash -- Yes --> CreateOp["Create Operation (type=purchase)"]
    CreateOp --> UpdateInv["Increase Inventory & Update Weighted Avg Cost"]
    UpdateInv --> CreateItems["Create OperationItems (price & stock snapshots)"]
    CreateItems --> CreateTx["Create FinanceTransaction (purchase_payment, -total)"]
    CreateTx --> Commit["Commit PostgreSQL Transaction"]
```

---

## 4. Sale Flow

```mermaid
flowchart LR
    Req["Sale Request (store, items)"] --> CheckStore["Verify active store & products"]
    CheckStore --> CheckStock{"All items have sufficient stock?"}
    CheckStock -- No --> Err["Abort Entire Sale & Return 400 Insufficient Stock"]
    CheckStock -- Yes --> Calc["Calculate revenue & COGS snapshot (Decimal)"]
    Calc --> CreateOp["Create Operation (type=sale)"]
    CreateOp --> DecInv["Decrease Inventory quantities"]
    DecInv --> CreateItems["Create OperationItems (unit_price + unit_cost_snapshot)"]
    CreateItems --> CreateTx["Create FinanceTransaction (sale_income, +revenue)"]
    CreateTx --> Commit["Commit PostgreSQL Transaction"]
```

---

## 5. Demand Adaptation Flow (Exponential Smoothing)

```mermaid
flowchart TD
    Trigger["Player runs Demand Adaptation"] --> Fetch["Fetch completed simulated days & actual sales per store/product"]
    Fetch --> ComputeActual["Compute average actual daily sales (A)"]
    ComputeActual --> LoadProfile["Load DemandProfile (D_old, alpha=0.30)"]
    LoadProfile --> Formula["D_new = alpha * A + (1 - alpha) * D_old"]
    Formula --> Clamp["Clamp D_new within [min_demand, max_demand]"]
    Clamp --> Save["Update DemandProfile.current_demand (past operations untouched)"]
    Save --> Log["Insert DemandAdaptationLog entry with reason"]
    Log --> Future["Next SimulationService run uses updated current_demand"]
```

---

## 6. Module Structure

### Backend (`backend/app/`)
- `core/` — Environment configuration (`config.py` with PostgreSQL/Neon URL validation, SSL enforcement, password masking), `Decimal` helpers (`decimal_utils.py`), centralized error handlers (`exceptions.py`).
- `database/` — PostgreSQL SQLAlchemy 2.x engine with `pool_pre_ping=True` (`session.py`), startup connectivity/migration guards, and idempotent empty-DB seed (`seed.py`).
- `models/` — 13 relational ORM models with native PostgreSQL constraints & indexes.
- `schemas/` — Pydantic v2 request/response schemas.
- `services/` — Domain business services (no SQLite dependencies).
- `api/` — Versioned REST routers (`/api/v1/*`).

### Frontend (`frontend/src/`)
- `main.tsx` — React 18 entry point (`createRoot`), checks `#root`, loads `index.css` & `App.css`, mounts `<App />`.
- `App.tsx` — Root component composing `QueryClientProvider`, `ToastProvider`, and `AppLayout`.
- `components/layout/AppLayout.tsx` — Navigation sidebar, mobile drawer, store scope selector, and page host.
- `components/common/ToastProvider.tsx` — Global toast notification context.
- `components/ui/ui.tsx` — Reusable `Card`, `KpiCard`, `Badge`, `Modal`, `ConfirmDialog`, `PaginationBar`.
- `components/store/StoreWorldCanvas.tsx` — Interactive evolving isometric SVG store world.
- `pages/` — 10 screen components.
- `hooks/useShopData.ts` — TanStack Query hooks.
- `services/api.ts` — Typed REST client configurable via `VITE_API_BASE_URL`.
- `types/api.ts` & `utils/format.ts` — Shared TypeScript types and pure formatting utilities.
