# 05. Глубокий разбор PostgreSQL, SQLAlchemy 2.x и Alembic (`05_DATABASE_DEEP_DIVE.md`)

---

## 1. ER-диаграмма всех 13 таблиц

```mermaid
erDiagram
    business_state {
        int id PK
        varchar stage
        int current_day
        timestamptz unlocked_at_shop
        timestamptz unlocked_at_chain
        timestamptz updated_at
    }
    stores ||--o{ inventories : has
    stores ||--o{ operations : records
    stores ||--o{ finance_transactions : tracks
    stores ||--o{ automation_rules : configures
    stores ||--o{ automation_logs : emits
    stores ||--o{ demand_profiles : forecasts
    stores ||--o{ demand_adaptation_logs : adapts
    suppliers ||--o{ products : supplies
    suppliers ||--o{ operations : delivers
    products ||--o{ inventories : stocked_in
    products ||--o{ operation_items : appears_in
    products ||--o{ automation_rules : monitored_by
    products ||--o{ demand_profiles : forecasted_by
    game_days ||--o{ operations : groups
    operations ||--o{ operation_items : contains
    operations ||--o{ finance_transactions : produces
    operations ||--o{ automation_logs : linked_from
    automation_rules ||--o{ automation_logs : produces
```

---

## 2. Подробный разбор каждой из 13 таблиц (`backend/app/models/entities.py`)

| # | Таблица | Что хранит и зачем нужна | Ключевые поля | Ограничения (Constraints / Indexes) | Кто обращается |
|---|---|---|---|---|---|
| 1 | `business_state` | Singleton-запись (`id=1`) с глобальным этапом бизнеса и текущим игровым днём | `stage` (`kiosk`/`shop`/`chain`), `current_day`, `unlocked_at_shop`, `unlocked_at_chain` | `CHECK (current_day >= 0)` | `ProgressionService`, `SimulationService`, `DemandAdaptationService`, `StoreService` |
| 2 | `stores` | Физические торговые точки (ларёк, магазин, филиалы сети) | `name`, `store_type`, `level` (1..3), `status`, `initial_capital`, `daily_operating_cost` | `CHECK (level BETWEEN 1 AND 3)`, `initial_capital >= 0`, `daily_operating_cost >= 0` | Все сервисы |
| 3 | `suppliers` | Оптовые поставщики | `name` (UNIQUE), `category_focus`, `reliability_note` | `UNIQUE(name)` | `ProductService`, `PurchaseService` |
| 4 | `products` | Глобальный каталог товаров с базовыми ценами | `sku` (UNIQUE), `name` (UNIQUE), `category`, `supplier_id` (FK `SET NULL`), `base_purchase_price`, `base_selling_price`, `is_active` | `CHECK (base_purchase_price > 0)`, `CHECK (base_selling_price > 0)`, `ix_products_category` | `ProductService`, `InventoryService`, `PurchaseService`, `SalesService` |
| 5 | `inventories` | Остатки и средневзвешенная себестоимость товара в конкретном магазине | `store_id` (FK `CASCADE`), `product_id` (FK `CASCADE`), `quantity`, `avg_unit_cost` (`NUMERIC(12,4)`) | **`UNIQUE(store_id, product_id)`**, `CHECK (quantity >= 0)`, `CHECK (avg_unit_cost >= 0)`, `ix_inventories_store_product` | `InventoryService`, `PurchaseService`, `SalesService`, `FinanceService`, `AutomationService`, `SimulationService` |
| 6 | `game_days` | Итоги каждого симулированного игрового дня | `day_number` (UNIQUE), `seed`, `total_customers`, `successful_sales`, `missed_sales`, `total_revenue`, `total_cogs`, `total_operating_expenses`, `summary_json` | `CHECK (day_number >= 1)`, `>= 0` на счётчики | `SimulationService`, `FinanceService`, `DemandAdaptationService` |
| 7 | `operations` | Неизменяемый журнал всех бизнес-событий | `store_id` (FK `RESTRICT`), `game_day_id` (FK `SET NULL`), `supplier_id`, `operation_type`, `source`, `total_amount`, `balance_before`, `balance_after`, `description` | `CHECK (total_amount >= 0)`, составные индексы `ix_operations_store_created`, `ix_operations_type_created` | `PurchaseService`, `SalesService`, `FinanceService`, `OperationService` |
| 8 | `operation_items` | Товарные строки внутри закупки/продажи со снимками цен и остатков | `operation_id` (FK `CASCADE`), `product_id` (FK `RESTRICT`), `quantity`, `unit_price`, `unit_cost_snapshot` (`NUMERIC(12,4)`), `total_amount`, `stock_before`, `stock_after` | `CHECK (quantity > 0)`, `stock_before >= 0`, `stock_after >= 0` | `PurchaseService`, `SalesService`, `FinanceService.get_cogs`, `DemandAdaptationService` |
| 9 | `finance_transactions` | Знаковый денежный регистр (главная книга кассы — Single Source of Truth!) | `store_id` (FK `RESTRICT`), `operation_id` (FK `RESTRICT`), `transaction_type`, `amount` (плюс/минус!) | `CHECK (amount != 0)`, `ix_fin_tx_store_type` | `FinanceService`, `PurchaseService`, `SalesService`, `StoreService` |
| 10 | `automation_rules` | Настроенные правила автозаказа | `name`, `store_id`, `product_id`, `minimum_quantity`, `reorder_quantity`, `is_active` | **`UNIQUE(store_id, product_id)`**, `minimum_quantity >= 0`, `reorder_quantity > 0` | `AutomationService` |
| 11 | `automation_logs` | Журнал срабатываний автоматизации (`EXECUTED` / `FAILED`) | `rule_id` (FK `CASCADE`), `store_id`, `product_id`, `operation_id` (FK `SET NULL`), `status`, `stock_at_check`, `requested_quantity`, `estimated_cost`, `message` | `stock_at_check >= 0`, `requested_quantity > 0`, `estimated_cost >= 0` | `AutomationService` |
| 12 | `demand_profiles` | Прогноз дневного спроса по паре (магазин, товар) | `store_id`, `product_id`, `base_demand`, `current_demand`, `adaptation_factor` (0.30), `min_demand`, `max_demand`, `last_adapted_day` | **`UNIQUE(store_id, product_id)`**, `base_demand > 0`, `current_demand > 0`, `0 < adaptation_factor <= 1` | `DemandAdaptationService`, `SimulationService`, `ProductService`, `StoreService` |
| 13 | `demand_adaptation_logs` | История всех пересчётов и сбросов прогноза | `store_id`, `product_id`, `previous_demand`, `actual_demand`, `new_demand`, `adaptation_factor`, `period_days`, `reason` | `previous_demand >= 0`, `actual_demand >= 0`, `new_demand > 0` | `DemandAdaptationService` |

---

## 3. Жизненный цикл SQLAlchemy `Session` (что важно не перепутать на собеседовании)

### Уровень 1 — Простыми словами
Представь черновик бухгалтера (`Session`):
- `db.add(obj)` — записать новую строчку карандашом на черновик (в PostgreSQL её ещё нет).
- `db.flush()` — отправить черновик в PostgreSQL внутри открытой транзакции, чтобы база выдала `id` (например `op.id`), но **ещё не закрепить** навсегда.
- `db.commit()` — поставить печать «УТВЕРЖДЕНО»: теперь изменения видны всем и сохранены на диск навсегда.
- `db.rollback()` — порвать черновик и отменить все `flush()`, которые были в этой транзакции.
- `db.refresh(obj)` — перечитать объект из базы, чтобы обновить значения, сгенерированные БД (`created_at`, `id`).

### Уровень 2 — Где каждый метод используется в Shop Tycoon
- **`db.flush()`** в `PurchaseService` и `SalesService`: мы создаём `Operation`, вызываем `db.flush()` — PostgreSQL выделяет `op.id` из sequence `operations_id_seq`, и мы тут же используем этот `op.id` для создания `OperationItem(operation_id=op.id)` и `FinanceTransaction(operation_id=op.id)` **внутри той же транзакции**!
- **`with db.begin_nested():`** создаёт SQL `SAVEPOINT`. Если на 3-м товаре в корзине случится ошибка, откатится весь savepoint (включая `Operation` и первые 2 товара), а в `except` вызовется `db.rollback()`.
- **`expire_on_commit=False`** в `SessionLocal`: позволяет безопасно обращаться к полям ORM-объектов после `commit()` для формирования Pydantic-ответа без лишних SQL-запросов.

---

## 4. Разбор реальных SQLAlchemy 2.x запросов из проекта

### Запрос 1 — Сумма кассы (`FinanceService.get_cash_balance`)
```python
stmt = select(func.coalesce(func.sum(FinanceTransaction.amount), 0))
if store_id is not None:
    stmt = stmt.where(FinanceTransaction.store_id == store_id)
result = db.scalar(stmt)
```
Эквивалентный SQL в PostgreSQL:
```sql
SELECT COALESCE(SUM(finance_transactions.amount), 0)
FROM finance_transactions
WHERE finance_transactions.store_id = 1;
```
`COALESCE(..., 0)` гарантирует возврат `0` вместо `NULL`, если транзакций ещё нет.

### Запрос 2 — Группировка денежных потоков по типу (`FinanceService.get_summary`)
```python
tx_stmt = select(
    FinanceTransaction.transaction_type,
    func.coalesce(func.sum(FinanceTransaction.amount), 0),
).group_by(FinanceTransaction.transaction_type)
```
За один SQL-запрос с `GROUP BY` PostgreSQL возвращает суммы по всем 5 типам (`initial_capital`, `sale_income`, `purchase_payment`, `operating_expense`, `owner_withdrawal`) вместо 5 отдельных запросов!

### Запрос 3 — Предотвращение проблемы N+1 через `joinedload` (`OperationService.list_operations`)
```python
stmt = select(Operation).options(
    joinedload(Operation.store),
    joinedload(Operation.supplier),
    joinedload(Operation.game_day),
    joinedload(Operation.items).joinedload(OperationItem.product),
)
rows = db.scalars(stmt.order_by(...).offset(...).limit(...)).unique().all()
```
- **Почему `joinedload` + `.unique()`?** Без `joinedload` вывод 20 операций вызвал бы 1 запрос за операциями + 20 за магазинами + 20 за строками + 60 за товарами (проблема **N+1**). `joinedload` загружает связи через `LEFT OUTER JOIN`, а `.unique()` в SQLAlchemy 2.x дедуплицирует родительские строки `Operation`, которые размножились из-за джойна с `operation_items`.

### Запрос 4 — Синхронизация PostgreSQL sequences (`migrate_sqlite_to_postgres.py`)
```sql
SELECT pg_get_serial_sequence('operations', 'id');
SELECT setval('public.operations_id_seq', 84, true);
```
Когда мы вставляем строки с явными `id` (1..84) при переносе из SQLite, счётчик `operations_id_seq` в PostgreSQL сам не двигается и остаётся на `1`. Без `setval` следующая покупка упала бы с `UniqueViolation: duplicate key value violates unique constraint "operations_pkey"`. Вызов `setval(..., 84, true)` говорит PostgreSQL: «следующий авто-ID будет 85».

---

## 5. Типичные вопросы интервьюера по SQL и PostgreSQL на базе твоей схемы

1. **Зачем `ON DELETE RESTRICT` на `operations.store_id` и `operation_items.product_id`, но `ON DELETE CASCADE` на `inventories.store_id`?**
   - *Ответ:* Нельзя случайно удалить магазин или товар, которые уже участвовали в финансовой истории — иначе сломается бухгалтерская сверка (`RESTRICT` защищает историю). А остатки, правила автоматизации и профили спроса не имеют смысла без магазина (`CASCADE`).
2. **Почему в `inventories` нужен `UNIQUE(store_id, product_id)`?**
   - *Ответ:* Чтобы в одном магазине физически не могли появиться две строки для одного товара «Artisan Coffee» (например 5 шт и 10 шт) — это гарантирует однозначный остаток на уровне БД.
3. **Зачем `NUMERIC(12, 4)` для `avg_unit_cost`, если деньги хранятся в `NUMERIC(12, 2)`?**
   - *Ответ:* При расчёте средневзвешенной себестоимости деление даёт дроби вроде `$1.3333`. Хранение 4 знаков после запятой минимизирует накопление ошибки округления при продаже партий по частям, сохраняя тождество `Assets == Equity`.
4. **Напиши SQL-запрос, который найдёт 5 самых продаваемых товаров в магазине #1 по выручке.**
   ```sql
   SELECT p.name, SUM(oi.quantity) AS units_sold, SUM(oi.total_amount) AS revenue
   FROM operation_items oi
   JOIN operations o ON o.id = oi.operation_id
   JOIN products p ON p.id = oi.product_id
   WHERE o.operation_type = 'sale' AND o.store_id = 1
   GROUP BY p.id, p.name
   ORDER BY revenue DESC
   LIMIT 5;
   ```
5. **Как проверить, что ни в одной таблице нет отрицательных остатков, и почему одного Python-кода недостаточно?**
   - *Ответ:* В `inventories` стоит `CHECK (quantity >= 0)`. Даже если внешний скрипт или баг в коде попытается списать товар в минус, сам PostgreSQL прервёт транзакцию с `CheckViolation`.
6. **Почему Alembic для Neon должен использовать `DATABASE_URL_UNPOOLED`, а приложение — `-pooler`?**
   - *Ответ:* Pooled-endpoint Neon использует PgBouncer в режиме транзакций (transaction pooling), который не поддерживает сессионное состояние, `SET search_path` между транзакциями и некоторые DDL-блокировки Alembic. Прямой unpooled-endpoint решает эту проблему.
