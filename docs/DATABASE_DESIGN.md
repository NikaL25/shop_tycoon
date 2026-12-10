# Database Design — Shop Tycoon (PostgreSQL 16 & Neon)

## 1. Engine & Deployment Model

Shop Tycoon runs on **PostgreSQL 16** via **Async SQLAlchemy 2.x** (`create_async_engine`, `AsyncSession`) and **async psycopg 3** (`postgresql+psycopg://`), with schema lifecycle managed strictly through **async Alembic** (`connection.run_sync` via `alembic upgrade head`).

- **Local Development:** PostgreSQL 16 Alpine container managed by `docker-compose.yml` with persistent named Docker volume `shop_tycoon_pgdata` (survives container restarts and `docker compose down`).
- **Cloud Deployment (Neon):** Serverless Lakebase PostgreSQL with TLS (`sslmode=require`), automatic connection health checks (`pool_pre_ping=True`) for scale-to-zero resilience, pooled endpoint (`DATABASE_URL` with `-pooler`) for runtime queries, and direct endpoint (`DATABASE_URL_UNPOOLED`) for Alembic migrations and bulk data migration.
- **No SQLite Fallback:** Application startup validates a PostgreSQL `DATABASE_URL` and checks Alembic-managed tables explicitly rather than calling `Base.metadata.create_all()`.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : issues
    USERS ||--|| BUSINESS_STATE : owns
    USERS ||--o{ STORES : owns
    USERS ||--o{ GAME_DAYS : simulates
    USERS ||--o{ PRODUCTS : creates_custom

    STORES ||--o{ INVENTORIES : holds
    STORES ||--o{ OPERATIONS : records
    STORES ||--o{ FINANCE_TRANSACTIONS : tracks
    STORES ||--o{ AUTOMATION_RULES : defines
    STORES ||--o{ AUTOMATION_LOGS : logs
    STORES ||--o{ DEMAND_PROFILES : forecasts
    STORES ||--o{ DEMAND_ADAPTATION_LOGS : adapts

    SUPPLIERS ||--o{ PRODUCTS : supplies
    SUPPLIERS ||--o{ OPERATIONS : fulfills

    PRODUCTS ||--o{ INVENTORIES : stocked_as
    PRODUCTS ||--o{ OPERATION_ITEMS : included_in
    PRODUCTS ||--o{ AUTOMATION_RULES : monitored_by
    PRODUCTS ||--o{ DEMAND_PROFILES : has_demand

    GAME_DAYS ||--o{ OPERATIONS : generates

    OPERATIONS ||--o{ OPERATION_ITEMS : contains
    OPERATIONS ||--o{ FINANCE_TRANSACTIONS : creates
    OPERATIONS ||--o{ AUTOMATION_LOGS : triggered_by

    AUTOMATION_RULES ||--o{ AUTOMATION_LOGS : emits

    USERS {
        serial id PK
        varchar email UK
        varchar hashed_password
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    REFRESH_TOKENS {
        serial id PK
        int user_id FK
        varchar token_hash UK
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }

    STORES {
        serial id PK
        int owner_id FK
        varchar name
        varchar store_type
        int level
        varchar status
        numeric initial_capital
        numeric daily_operating_cost
        timestamptz created_at
    }

    SUPPLIERS {
        serial id PK
        varchar name UK
        varchar category_focus
        varchar reliability_note
        timestamptz created_at
    }

    PRODUCTS {
        serial id PK
        varchar sku UK
        varchar name UK
        varchar description
        varchar category
        varchar icon
        int supplier_id FK
        numeric base_purchase_price
        numeric base_selling_price
        boolean is_active
        timestamptz created_at
    }

    INVENTORIES {
        serial id PK
        int store_id FK
        int product_id FK
        int quantity
        numeric avg_unit_cost
        timestamptz updated_at
    }

    GAME_DAYS {
        serial id PK
        int day_number UK
        int seed
        int total_customers
        int successful_sales
        int missed_sales
        numeric total_revenue
        numeric total_cogs
        numeric total_operating_expenses
        text summary_json
        timestamptz created_at
    }

    OPERATIONS {
        serial id PK
        int store_id FK
        int game_day_id FK
        int supplier_id FK
        varchar operation_type
        varchar source
        numeric total_amount
        numeric balance_before
        numeric balance_after
        varchar description
        timestamptz created_at
    }

    OPERATION_ITEMS {
        serial id PK
        int operation_id FK
        int product_id FK
        int quantity
        numeric unit_price
        numeric unit_cost_snapshot
        numeric total_amount
        int stock_before
        int stock_after
    }

    FINANCE_TRANSACTIONS {
        serial id PK
        int store_id FK
        int operation_id FK
        varchar transaction_type
        numeric amount
        varchar description
        timestamptz created_at
    }

    AUTOMATION_RULES {
        serial id PK
        varchar name
        int store_id FK
        int product_id FK
        int minimum_quantity
        int reorder_quantity
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    AUTOMATION_LOGS {
        serial id PK
        int rule_id FK
        int store_id FK
        int product_id FK
        int operation_id FK
        varchar status
        int stock_at_check
        int requested_quantity
        numeric estimated_cost
        varchar message
        timestamptz created_at
    }

    DEMAND_PROFILES {
        serial id PK
        int store_id FK
        int product_id FK
        numeric base_demand
        numeric current_demand
        numeric adaptation_factor
        numeric min_demand
        numeric max_demand
        int last_adapted_day
        timestamptz updated_at
    }

    DEMAND_ADAPTATION_LOGS {
        serial id PK
        int store_id FK
        int product_id FK
        numeric previous_demand
        numeric actual_demand
        numeric new_demand
        numeric adaptation_factor
        int period_days
        varchar reason
        timestamptz created_at
    }

    BUSINESS_STATE {
        int id PK
        varchar stage
        int current_day
        timestamptz unlocked_at_shop
        timestamptz unlocked_at_chain
        timestamptz updated_at
    }
```

---

## 3. PostgreSQL Data Types & Integrity Constraints

- **Native PostgreSQL Types:**
  - Exact money & demand: `NUMERIC(12, 2)`, `NUMERIC(12, 4)` (weighted average cost), `NUMERIC(8, 2)`, `NUMERIC(4, 2)` mapped strictly to Python `Decimal`.
  - Timestamps: `TIMESTAMP WITH TIME ZONE` (`DateTime(timezone=True)`) storing UTC instants.
  - Booleans: native `BOOLEAN`.
  - Primary keys: `INTEGER` backed by PostgreSQL `SERIAL` sequences (`<table_name>_id_seq`), synchronized via `setval(pg_get_serial_sequence(...), MAX(id), true)` after data migration.
- **Native Foreign Keys:** Always enforced by PostgreSQL (`ON DELETE CASCADE`, `ON DELETE RESTRICT`, `ON DELETE SET NULL`).
- **Unique Constraints:**
  - `inventories(store_id, product_id)`
  - `automation_rules(store_id, product_id)`
  - `demand_profiles(store_id, product_id)`
  - `products.sku`, `products.name`, `suppliers.name`, `game_days.day_number`
- **CHECK Constraints:**
  - `inventories.quantity >= 0`, `avg_unit_cost >= 0`
  - `products.base_purchase_price > 0`, `base_selling_price > 0`
  - `operation_items.quantity > 0`, `stock_before >= 0`, `stock_after >= 0`
  - `finance_transactions.amount != 0`
  - `automation_rules.minimum_quantity >= 0`, `reorder_quantity > 0`
  - `demand_profiles.adaptation_factor > 0 AND adaptation_factor <= 1`
- **Indexes:** Composite and single-column B-tree indexes on `(store_id, product_id)`, `(store_id, created_at)`, `(operation_type, created_at)`, `(store_id, transaction_type)`, and all foreign key columns.

---

## 4. Financial & Accounting Model

1. **Cash Balance (Ledger Sum):**
   `Cash Balance = Initial Capital + Sale Income - Purchase Payments - Operating Expenses - Owner Withdrawals`
2. **Inventory Valuation & Cost of Goods Sold (COGS):**
   - Buying inventory moves cash into Inventory Value (`new_avg_cost = (old_qty * old_avg_cost + bought_qty * purchase_price) / (old_qty + bought_qty)`).
   - Selling inventory snapshots `unit_cost_snapshot = inventory.avg_unit_cost` on `OperationItem`.
3. **Accrual P&L:**
   - `Gross Profit = Revenue - COGS`
   - `Net Profit = Gross Profit - Operating Expenses`
   - `Owner Withdrawals` never reduce Net Profit.
4. **Reconciliation Identity:**
   `Cash Balance + Inventory Value == Initial Capital + Net Profit - Owner Withdrawals`
