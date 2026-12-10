# System Architecture — Shop Tycoon

## 1. Architectural Overview

Shop Tycoon uses a clean **layered Full-stack architecture**:
- **Frontend (`frontend/`):** Classic Vite + React 18 + TypeScript SPA (`index.html` → `src/main.tsx` → `src/App.tsx` → `BrowserRouter` → `AuthProvider` → `ProtectedRoute` → `AppLayout`). Uses **React Router DOM** URL routing (`/login`, `/register`, `/dashboard`, `/stores`, `/stores/:storeId`, `/inventory`, `/purchases`, `/sales`, `/finance`, `/operations`, `/automation`, `/demand`, `/growth`) and **targeted TanStack Query invalidation** via centralized `src/hooks/queryKeys.ts`. Communicates strictly over HTTP REST JSON with `credentials: 'include'` and Double-Submit CSRF headers — **never connects directly to PostgreSQL**.
- **Backend (`backend/`):** Fully **async FastAPI** routers, JWT + HttpOnly cookie + CSRF authentication (`get_current_user`), Pydantic v2 validation, stateless async domain Services with **PostgreSQL `SELECT ... FOR UPDATE` pessimistic row locking**, async SQLAlchemy 2.x (`create_async_engine`, `AsyncSession`, `psycopg 3`), and async Alembic migrations (`run_sync`).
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

    UI->>API: HTTP Request (HttpOnly JWT Cookie + X-CSRF-Token / Bearer)
    API->>API: Authenticate via get_current_user & validate Pydantic v2 payload
    API->>Svc: Call async service with injected AsyncSession & owner_id
    Svc->>PG: Begin atomic transaction + SELECT ... FOR UPDATE (ordered by product_id ASC)
    Svc->>PG: Verify store ownership & live stock / cash balance under lock
    alt Validation fails
        Svc-->>API: Raise DomainError (400 / 401 / 403 / 404 / 409)
        API-->>UI: Clean JSON error {code, message, details}
        UI->>UI: Display Toast notification
    else Validation succeeds
        Svc->>PG: Insert Operation + Items + FinanceTransaction + Update Inventory
        Svc->>PG: await db.commit()
        Svc-->>API: Return typed response
        API-->>UI: 200 / 201 JSON
        UI->>UI: Targeted TanStack Query invalidation (only affected queryKeys)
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
    Req["Sale Request (store, items)"] --> CheckStore["Verify store owned by current_user"]
    CheckStore --> LockInv["SELECT Inventory ... ORDER BY product_id ASC FOR UPDATE"]
    LockInv --> CheckStock{"All locked items have sufficient stock?"}
    CheckStock -- No --> Err["Rollback & Return 409 Conflict (INSUFFICIENT_STOCK)"]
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
- `core/` — Environment configuration (`config.py` with PostgreSQL/Neon/JWT settings), Argon2 + JWT + cookie helpers (`security.py`), Windows `SelectorEventLoop` factory (`loop.py`), `Decimal` helpers (`decimal_utils.py`), centralized error handlers (`exceptions.py`).
- `database/` — Async SQLAlchemy 2.x engine (`create_async_engine`, `AsyncSessionLocal`, `get_db`, `dispose_engine`) with `pool_pre_ping=True`, startup connectivity/migration guards (`run_sync`), and async global/per-user seed (`seed.py`).
- `models/` — 15 relational ORM models (including `User` and `RefreshToken`) with multi-tenant `owner_id` scoping and native PostgreSQL constraints & indexes.
- `schemas/` — Pydantic v2 request/response schemas (including `auth.py`).
- `services/` — Fully async domain business services (`AuthService`, `PurchaseService`, `SalesService`, `FinanceService`, `StoreService`, `ProductService`, `InventoryService`, `OperationService`, `SimulationService`, `AutomationService`, `DemandAdaptationService`, `ProgressionService`) with `SELECT ... FOR UPDATE` row locking.
- `api/` — Versioned async REST routers (`/api/v1/auth/*` + protected business routers) and `get_current_user` / CSRF dependencies (`deps.py`).

### Frontend (`frontend/src/`)
- `main.tsx` — React 18 entry point (`createRoot`), checks `#root`, loads `index.css` & `App.css`, mounts `<App />`.
- `App.tsx` — Root component composing `QueryClientProvider`, `ToastProvider`, `BrowserRouter`, `AuthProvider`, `ProtectedRoute`, and all declarative `<Routes>`.
- `components/auth/` — `AuthProvider.tsx` (session bootstrap via `/auth/me`, login/register/logout with full React Query cache clearing) and `ProtectedRoute.tsx`.
- `components/layout/AppLayout.tsx` — `NavLink` navigation sidebar, mobile drawer, user sign-out control, store scope selector, and `<Outlet />`.
- `components/common/ToastProvider.tsx` — Global toast notification context.
- `components/ui/ui.tsx` — Reusable `Card`, `KpiCard`, `Badge`, `Modal`, `ConfirmDialog`, `PaginationBar`.
- `components/store/StoreWorldCanvas.tsx` — Interactive evolving isometric SVG store world.
- `pages/` — 12 screen components (`LoginPage`, `RegisterPage` + 10 protected gameplay pages; `StoreWorldPage` supports `/stores/:storeId` via `useParams`).
- `hooks/queryKeys.ts` & `hooks/useShopData.ts` — Centralized query key factory and targeted per-mutation TanStack Query invalidation.
- `services/api.ts` — Typed REST client with `credentials: 'include'`, `X-CSRF-Token` header attachment, and transparent single-retry refresh on `401`.
- `types/api.ts` & `utils/format.ts` — Shared TypeScript types and pure formatting utilities.
