# System Architecture — Shop Tycoon

## 1. Architectural Overview

Shop Tycoon uses a clean, modular **layered architecture** separating presentation (React + TypeScript), HTTP transport (FastAPI routers & Pydantic schemas), business logic (stateless domain Services), and persistence (SQLAlchemy 2.x ORM + SQLite via Alembic migrations).

All financial math, stock validation, simulation randomness, automation rules, and demand adaptation live exclusively on the **backend**. The frontend never duplicates financial formulas; it renders server-computed metrics and triggers typed API mutations.

```mermaid
flowchart TD
    User["Player / Reviewer (Browser)"] --> Frontend["React + TypeScript + Vite + Tailwind"]
    Frontend -->|"TanStack Query (REST / JSON)"| API["FastAPI Routers (/api/v1/*)"]
    API --> Schemas["Pydantic v2 Validation & Serialization"]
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

    Services --> ORM["SQLAlchemy 2.x ORM + Sessions"]
    ORM --> DB[("SQLite Database (shop_tycoon.db)")]
    Alembic["Alembic Migrations"] --> DB
```

---

## 2. Frontend ↔ Backend Interaction

```mermaid
sequenceDiagram
    participant UI as React UI (TanStack Query)
    participant API as FastAPI Router
    participant Svc as Domain Service
    participant DB as SQLite (SQLAlchemy)

    UI->>API: HTTP Request (JSON)
    API->>API: Validate payload via Pydantic
    API->>Svc: Call service with injected Session
    Svc->>DB: Begin atomic transaction
    Svc->>DB: Validate state (balance / stock)
    alt Validation fails
        Svc-->>API: Raise DomainError (400 / 409)
        API-->>UI: Clean JSON error {code, message, details}
        UI->>UI: Show toast / inline alert
    else Validation succeeds
        Svc->>DB: Insert Operation + Items + FinanceTransaction + Update Inventory
        Svc->>DB: Commit transaction
        Svc-->>API: Return typed response
        API-->>UI: 200 / 201 JSON
        UI->>UI: Invalidate affected TanStack Query keys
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
    CreateTx --> Commit["Commit Atomic Transaction"]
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
    CreateTx --> Commit["Commit Atomic Transaction"]
```

---

## 5. Demand Adaptation Flow (Exponential Smoothing)

```mermaid
flowchart TD
    Trigger["Player runs Demand Adaptation"] --> Fetch["Fetch completed simulated days & actual sales per store/product"]
    Fetch --> ComputeActual["Compute average actual daily sales (A)"]
    ComputeActual --> LoadProfile["Load DemandProfile (D_old, alpha=0.3)"]
    LoadProfile --> Formula["D_new = alpha * A + (1 - alpha) * D_old"]
    Formula --> Clamp["Clamp D_new within [min_demand, max_demand]"]
    Clamp --> Save["Update DemandProfile.current_demand (past operations untouched)"]
    Save --> Log["Insert DemandAdaptationLog entry with reason"]
    Log --> Future["Next SimulationService run uses updated current_demand"]
```

---

## 6. Module Structure

### Backend (`backend/app/`)
- `core/` — Settings, `Decimal` utilities, centralized domain exceptions and FastAPI error handlers.
- `database/` — SQLAlchemy engine (with SQLite `PRAGMA foreign_keys=ON`), `SessionLocal`, `Base`, FastAPI `get_db` dependency, and initial seed loader.
- `models/` — Relational ORM models with indexes, foreign keys, unique constraints, and CHECK constraints.
- `schemas/` — Pydantic v2 request/response models with strict validation and pagination envelopes.
- `services/` — Isolated business services (`StoreService`, `ProductService`, `InventoryService`, `PurchaseService`, `SalesService`, `FinanceService`, `SimulationService`, `AutomationService`, `DemandAdaptationService`, `ProgressionService`).
- `api/` — Versioned REST routers (`/api/v1/*`) delegating cleanly to services.

### Frontend (`frontend/src/`)
- `app/` — App shell, router/navigation, QueryClientProvider, toast notifications.
- `components/` — Reusable UI primitives (KPI cards, data table toolbar, modal, badges, visual isometric StoreWorld).
- `features/` — Domain widgets (store switcher, quick purchase cart, quick POS sale, owner withdrawal modal, day simulator control).
- `pages/` — 10 dedicated screens (Dashboard, Store World, Inventory, Suppliers & Purchases, Sales POS, Finance & Reconciliation, Operations Log, Automation, Demand Adaptation, Business Growth).
- `hooks/` — TanStack Query hooks for fetching and mutating API data with automatic cache invalidation.
- `services/` — Typed Fetch API client with centralized error parsing.
- `types/` — Shared TypeScript interfaces matching backend Pydantic schemas.
