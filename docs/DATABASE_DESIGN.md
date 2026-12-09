# Database Design — Shop Tycoon

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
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

    STORES {
        int id PK
        string name
        string store_type
        int level
        string status
        numeric initial_capital
        numeric daily_operating_cost
        datetime created_at
    }

    SUPPLIERS {
        int id PK
        string name UK
        string category_focus
        string reliability_note
        datetime created_at
    }

    PRODUCTS {
        int id PK
        string sku UK
        string name UK
        string description
        string category
        string icon
        int supplier_id FK
        numeric base_purchase_price
        numeric base_selling_price
        boolean is_active
        datetime created_at
    }

    INVENTORIES {
        int id PK
        int store_id FK
        int product_id FK
        int quantity
        numeric avg_unit_cost
        datetime updated_at
    }

    GAME_DAYS {
        int id PK
        int day_number UK
        int seed
        int total_customers
        int successful_sales
        int missed_sales
        numeric total_revenue
        numeric total_cogs
        numeric total_operating_expenses
        text summary_json
        datetime created_at
    }

    OPERATIONS {
        int id PK
        int store_id FK
        int game_day_id FK
        int supplier_id FK
        string operation_type
        string source
        numeric total_amount
        numeric balance_before
        numeric balance_after
        string description
        datetime created_at
    }

    OPERATION_ITEMS {
        int id PK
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
        int id PK
        int store_id FK
        int operation_id FK
        string transaction_type
        numeric amount
        string description
        datetime created_at
    }

    AUTOMATION_RULES {
        int id PK
        string name
        int store_id FK
        int product_id FK
        int minimum_quantity
        int reorder_quantity
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    AUTOMATION_LOGS {
        int id PK
        int rule_id FK
        int store_id FK
        int product_id FK
        int operation_id FK
        string status
        int stock_at_check
        int requested_quantity
        numeric estimated_cost
        string message
        datetime created_at
    }

    DEMAND_PROFILES {
        int id PK
        int store_id FK
        int product_id FK
        numeric base_demand
        numeric current_demand
        numeric adaptation_factor
        numeric min_demand
        numeric max_demand
        int last_adapted_day
        datetime updated_at
    }

    DEMAND_ADAPTATION_LOGS {
        int id PK
        int store_id FK
        int product_id FK
        numeric previous_demand
        numeric actual_demand
        numeric new_demand
        numeric adaptation_factor
        int period_days
        string reason
        datetime created_at
    }

    BUSINESS_STATE {
        int id PK
        string stage
        int current_day
        datetime unlocked_at_shop
        datetime unlocked_at_chain
        datetime updated_at
    }
```

---

## 2. Key Integrity Constraints

- **Foreign Keys:** Enforced in SQLite via `PRAGMA foreign_keys=ON` on every connection.
- **Unique Constraints:**
  - `inventories(store_id, product_id)` — guarantees a product can never appear twice in the same store's inventory.
  - `automation_rules(store_id, product_id)` — prevents conflicting duplicate auto-reorder rules for the same store and product.
  - `demand_profiles(store_id, product_id)` — one active demand forecast profile per store/product pair.
  - `products.sku`, `products.name`, `suppliers.name`, `game_days.day_number`.
- **CHECK Constraints:**
  - `inventories.quantity >= 0` — prevents negative stock at the database level.
  - `inventories.avg_unit_cost >= 0`.
  - `products.base_purchase_price > 0` and `products.base_selling_price > 0`.
  - `operation_items.quantity > 0`, `unit_price >= 0`, `unit_cost_snapshot >= 0`, `stock_before >= 0`, `stock_after >= 0`.
  - `operations.total_amount >= 0`.
  - `finance_transactions.amount != 0`.
  - `automation_rules.minimum_quantity >= 0` and `reorder_quantity > 0`.
  - `demand_profiles.base_demand > 0`, `current_demand > 0`, `adaptation_factor > 0 AND adaptation_factor <= 1`.
- **Indexes:** Added on `store_id`, `product_id`, `operation_id`, `operation_type`, `transaction_type`, `game_day_id`, and `created_at` to keep filtered/sorted tables fast as operations grow.

---

## 3. Financial & Accounting Model

### Monetary Precision
All currency fields use `Numeric(12, 2)` (and `Numeric(12, 4)` for `avg_unit_cost` to minimize rounding drift during weighted-average recalculation) mapped to Python `Decimal`. Floating-point `float` is never used for money.

### Cash Flow vs. Profit Separation
1. **Cash Balance (Ledger Sum):**
   `Cash Balance = Initial Capital + Sale Income - Purchase Payments - Operating Expenses - Owner Withdrawals`
   Every cash movement creates an immutable `FinanceTransaction` row linked to an `Operation`.
2. **Inventory Valuation & Cost of Goods Sold (COGS):**
   - Buying inventory **reduces cash** and **increases inventory value** (an asset swap, NOT an immediate P&L expense).
   - Weighted average unit cost updates on purchase:
     `new_avg_cost = (old_qty * old_avg_cost + bought_qty * purchase_price) / (old_qty + bought_qty)`
   - Selling inventory records `unit_cost_snapshot = inventory.avg_unit_cost` on `OperationItem`. Changing product prices later never alters historical COGS or revenue.
3. **Profit & Loss (P&L):**
   - `Revenue = SUM(sale_income)`
   - `COGS = SUM(sale_item.quantity * sale_item.unit_cost_snapshot)`
   - `Gross Profit = Revenue - COGS`
   - `Net Profit = Gross Profit - Operating Expenses`
   - `Owner Withdrawals` are reported separately and **never subtracted from Net Profit**.
4. **Reconciliation Identity:**
   `Cash Balance + Inventory Value == Initial Capital + Net Profit - Owner Withdrawals`
   `FinanceService.reconcile()` checks this accounting identity plus 5 additional invariants (initial capital match, ledger sum match, sales totals match, COGS match, and zero negative stock).
