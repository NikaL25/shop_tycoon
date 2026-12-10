# 07. Полный технический разбор всех 17 бизнес-функций (`07_BUSINESS_FEATURES.md`)

> Каждая из 17 обязательных функций разобрана по единому шаблону: бизнес-смысл → сценарий → архитектура → файлы и функции → код → PostgreSQL → ошибки → альтернативы → **вопросы интервьюера с ответами и дожимающими вопросами**.

---

## Фича 1. Магазины (`Stores`)

1. **Бизнес-смысл:** Магазин — главная операционная единица бизнеса. Игрок начинает с одного уличного ларька (`Sunrise Corner Stall`) и дорастает до сети из нескольких независимых филиалов.
2. **Пользовательский сценарий:** В сайдбаре (`AppLayout`) игрок выбирает «All Stores» или конкретный магазин; на экране `Store World` видит его 2.5D-витрину, аренду, баланс и остатки; на этапе Retail Chain открывает новые филиалы.
3. **Архитектура:** `AppLayout.tsx`, `StoreWorldPage.tsx`, `ProgressionPage.tsx` → `useStores` / `useCreateStore` → `api/catalog.py` → `StoreService` → PostgreSQL `stores`.
4. **Файлы:** `backend/app/services/catalog_service.py`, `backend/app/api/catalog.py`, `backend/app/schemas/store.py`, `frontend/src/pages/StoreWorldPage.tsx`.
5. **Функции:** `StoreService.list_stores`, `get_store`, `create_store`, `update_store`.
6. **Последовательность:** `POST /api/v1/stores` → проверка `BusinessState.stage == 'chain'` и лимита `< 5` → создание `Store` → создание операции `initial_capital` + `FinanceTransaction` → создание `Inventory(qty=0)` и `DemandProfile` для всех товаров → `db.commit()`.
7. **Ключевой код:** При открытии филиала начальный капитал записывается не просто в колонку `stores.initial_capital`, а обязательно проводится через `Operation` + `FinanceTransaction`, чтобы касса и сверка сразу сошлись.
8. **PostgreSQL:** `stores`, `operations`, `finance_transactions`, `inventories`, `demand_profiles`.
9. **Проверки и ошибки:** Попытка открыть второй магазин до Stage 3 → `BusinessRuleError` (HTTP `409`). Лимит > 5 магазинов → `409`.
10. **Архитектурные решения:** Изоляция данных по `store_id` в каждой дочерней таблице вместо единого глобального склада — позволяет честно сравнивать прибыльность филиалов.
11. **Вопросы и ответы (с дожимом):**
    - *В1: Почему баланс магазина не хранится в колонке `stores.cash_balance`?* → О: Чтобы избежать рассинхронизации. Баланс всегда вычисляется как `SUM(finance_transactions.amount)` по `store_id`. *Дожим: А если транзакций станет 10 миллионов?* → Тогда добавим периодические снапшоты/материализованные итоги (`balance_snapshots`) с сохранением леджера как источника истины.
    - *В2: Что происходит с товарами при создании нового филиала?* → Автоматически инициализируются строки `Inventory(quantity=0)` и `DemandProfile` с базовым спросом по всем активным товарам.
    - *В3: Почему нельзя удалить магазин с историей операций?* → В `operations.store_id` и `finance_transactions.store_id` стоит `ON DELETE RESTRICT` — удаление сломало бы финансовый аудит; вместо удаления предусмотрен `status='inactive'`.

---

## Фича 2. Товары и Поставщики (`Products & Suppliers`)

1. **Бизнес-смысл:** Каталог товаров с оптовыми и розничными ценами, категориями и привязкой к поставщикам.
2. **Пользовательский сценарий:** На `InventoryPage` игрок ищет/сортирует каталог и через модалку «Add Product» добавляет новый товар (SKU, цены, категория, поставщик, базовый спрос).
3. **Архитектура:** `InventoryPage.tsx`, `PurchasesPage.tsx` → `api.getProducts` / `api.createProduct` → `api/catalog.py` → `ProductService`.
4. **Файлы:** `backend/app/services/catalog_service.py`, `backend/app/schemas/product.py`, `frontend/src/pages/InventoryPage.tsx`.
5. **Функции:** `ProductService.list_suppliers`, `list_products`, `create_product`, `update_product`.
6. **Последовательность:** `ProductCreate` проверяет `base_selling_price > base_purchase_price` → `INSERT products` → `db.flush()` → цикл по всем существующим `Store` → создание `Inventory(qty=0)` и `DemandProfile` → `db.commit()`.
7. **Разбор кода:** `@model_validator(mode="after") def validate_margin` в `schemas/product.py` блокирует создание заведомо убыточного товара ещё на уровне Pydantic (HTTP `422`).
8. **PostgreSQL:** `suppliers`, `products` (`UNIQUE(sku)`, `UNIQUE(name)`, `CHECK(price > 0)`), `inventories`, `demand_profiles`.
9. **Проверки и ошибки:** Дубликат SKU/имени → `IntegrityError` → централизованный `409 DATA_CONFLICT`. Изменение цены существующего товара в `update_product` **не меняет** старые операции (там сохранены снимки `unit_price` и `unit_cost_snapshot`).
10. **Архитектурные решения:** Глобальный каталог товаров + локальные остатки/прогнозы в каждом магазине (классическая модель retail ERP).
11. **Вопросы и ответы:**
    - *В: Если сегодня поднять цену кофе с \$4.50 до \$7.50, изменится ли выручка за прошлую неделю?* → Нет! В `operation_items` сохраняются неизменяемые `unit_price` и `unit_cost_snapshot`. Это проверено отдельным автотестом `test_purchase_and_sale_update_stock_balance_and_reconcile`.

---

## Фича 3. Складские остатки (`Inventory`)

1. **Бизнес-смысл:** Точный учёт количества каждого товара на полках каждого магазина и его текущей учётной себестоимости.
2. **Пользовательский сценарий:** На `InventoryPage` игрок фильтрует товары по статусам `Out of Stock (0)`, `Low Stock (< 8)`, `In Stock`, а в `StoreWorldCanvas` визуально видит заполненность полок.
3. **Архитектура:** `InventoryPage.tsx`, `StoreWorldCanvas.tsx` → `api.getInventory` → `InventoryService.list_inventory` → `inventories`.
4. **Файлы:** `backend/app/services/catalog_service.py`, `backend/app/models/entities.py`.
5. **Функции:** `InventoryService.list_inventory`, `LOW_STOCK_THRESHOLD = 8`.
6. **Последовательность:** `SELECT Inventory JOIN Product JOIN Store` с `joinedload`, фильтрация, вычисление `stock_value = qty * avg_unit_cost` и `potential_revenue = qty * selling_price` через `Decimal`.
7. **Разбор кода:** `UniqueConstraint("store_id", "product_id")` + `CheckConstraint("quantity >= 0")` гарантируют уникальность строки и невозможность отрицательного остатка на уровне PostgreSQL.
8. **PostgreSQL:** `inventories` (составной индекс `ix_inventories_store_product`).
9. **Проверки и ошибки:** Нет дублирования товара в одном магазине; при обнулении остатка после продажи `avg_unit_cost` сбрасывается в `0.0000`.
10. **Архитектурные решения:** Метод **средневзвешенной себестоимости (Weighted Average Cost)** вместо FIFO-партий — проще в сопровождении и идеально подходит для розничной торговли однородными товарами.
11. **Вопросы и ответы:**
    - *В: Почему средневзвешенная себестоимость, а не FIFO?* → FIFO требует отдельной таблицы партий (`inventory_lots`) и списания по партиям. Weighted Average Cost хранится в одном поле `avg_unit_cost` (`Numeric(12, 4)`), точно считает COGS и идеально сходится в балансовом уравнении. *Дожим: Когда FIFO станет обязателен?* → Когда появятся сроки годности (скоропортящиеся продукты).

---

## Фича 4. Покупатели (`Customers`)

1. **Бизнес-смысл:** Источник спроса и выручки магазина — как ручные покупатели на кассе, так и поток сгенерированных посетителей в симуляции.
2. **Пользовательский сценарий:** В `Dashboard` и `StoreWorldCanvas` игрок видит число посетителей, анимированных человечков в торговом зале и отчёт по дням (`visitors`, `sales`, `missed`).
3. **Архитектура:** `SimulationService` + `FinanceService.get_summary` + `StoreWorldCanvas.tsx`.
4. **Файлы:** `backend/app/services/simulation_service.py`, `backend/app/services/finance_service.py`, `frontend/src/components/store/StoreWorldCanvas.tsx`.
5. **Функции:** `SimulationService.run_days`, `FinanceService.get_summary` (`total_customers = sim_customers + manual_sales`).
6. **Последовательность:** Количество посетителей на день = производная от суммы `current_demand * level_multiplier` с разбросом `±18%`; каждый покупатель формирует корзину из 1–3 товаров с весами спроса.
7. **Разбор кода:** Если товара на складе меньше, чем хочет покупатель, он покупает доступный остаток, а остаток желания фиксируется в `missed_sales` и `missed_by_product` (в `game_days.summary_json`).
8. **PostgreSQL:** `game_days.total_customers`, `successful_sales`, `missed_sales`, `summary_json`.
9. **Проверки и ошибки:** Ограничение `max(3, min(45, ...))` и глобальный бюджет `max_operations_per_simulation = 2000` не дают симуляции повесить сервер.
10. **Архитектурные решения:** Покупатели моделируются агрегированно по дням и чекам, а не отдельной таблицей `customers` — так как в игре нет CRM/профилей постоянных клиентов.
11. **Вопросы и ответы:**
    - *В: Как рост уровня магазина влияет на покупателей?* → Через `LEVEL_TRAFFIC_MULTIPLIER`: Lvl 1 (Stall) = `1.00x`, Lvl 2 (Shop) = `1.35x`, Lvl 3 (Chain Branch) = `1.55x`.

---

## Фича 5. Закупки (`Purchases`)

1. **Бизнес-смысл:** Пополнение полок у оптовых поставщиков за деньги из кассы магазина.
2. **Пользовательский сценарий:** На `PurchasesPage` (экран в стиле терминала супермаркета) игрок выбирает поставщика, добавляет партии `+10`/`+1`, видит живую проверку бюджета и подтверждает поставку в `ConfirmDialog`.
3. **Архитектура:** `PurchasesPage.tsx` → `useCreatePurchase` → `POST /api/v1/purchases` → `PurchaseService.execute_purchase`.
4. **Файлы:** `backend/app/services/purchase_service.py`, `frontend/src/pages/PurchasesPage.tsx`.
5. **Функции:** `PurchaseService.execute_purchase`.
6. **Последовательность:** Валидация магазина/товаров → расчёт `total_cost` в `Decimal` → проверка `cash_balance >= total_cost` → в `begin_nested()` создание `Operation`, обновление `Inventory` (`qty` + `avg_unit_cost`), создание `OperationItem` и `FinanceTransaction(-total_cost)` → `commit()`.
7. **Разбор кода (пересчёт средневзвешенной себестоимости):**
   ```python
   prev_value = Decimal(stock_before) * Decimal(inv.avg_unit_cost)
   new_value = prev_value + (Decimal(qty) * unit_price)
   inv.quantity = stock_after
   inv.avg_unit_cost = to_unit_cost(new_value / Decimal(stock_after))
   ```
8. **PostgreSQL:** `operations`, `operation_items`, `inventories`, `finance_transactions`.
9. **Проверки и ошибки:** Если `balance_before < total_cost` → `InsufficientFundsError` (HTTP `400`), ни склад, ни касса, ни журнал операций не изменяются.
10. **Архитектурные решения:** Единый `PurchaseService` используется и ручным интерфейсом (`source="manual"`), и автоматизацией (`source="automation"`).
11. **Вопросы и ответы:**
    - *В: Уменьшает ли закупка чистую прибыль сразу?* → Нет! В бухгалтерии покупка товара — обмен актива «Деньги» на актив «Товарный запас». В расходы (COGS) стоимость попадёт только в момент продажи.

---

## Фича 6. Продажи (`Sales`)

1. **Бизнес-смысл:** Реализация товаров со склада покупателям за наличные с фиксацией выручки и списанием себестоимости.
2. **Пользовательский сценарий:** На `SalesPage` игрок собирает корзину покупателя и нажимает «Complete Customer Sale» (или запускает симуляцию).
3. **Архитектура:** `SalesPage.tsx` → `useCreateSale` → `POST /api/v1/sales` → `SalesService.execute_sale`.
4. **Файлы:** `backend/app/services/sales_service.py`, `frontend/src/pages/SalesPage.tsx`.
5. **Функции:** `SalesService.execute_sale`.
6. **Последовательность:** Фаза 1 — суммирование `requested_by_product` и проверка наличия **по всем позициям до любой записи** → Фаза 2 — внутри `begin_nested()` создание `Operation`, списание `Inventory`, запись `OperationItem` с `unit_cost_snapshot`, запись `FinanceTransaction(+total_revenue)` → `commit()`.
7. **Разбор кода:** Даже если в запросе передали `[Coffee x2, Coffee x3]` двумя строками, `requested_by_product[coffee.id]` сложит их в `5` до проверки остатка!
8. **PostgreSQL:** `operations`, `operation_items`, `inventories`, `finance_transactions`.
9. **Проверки и ошибки:** Нехватка хотя бы по одному товару → `InsufficientStockError` (HTTP `400`), полная отмена всей корзины (атомарность доказана тестом `test_sale_atomicity_prevents_partial_execution`).
10. **Архитектурные решения:** Двухфазная проверка + `SAVEPOINT` + DB `CHECK(quantity >= 0)` создают тройную защиту от отрицательных остатков.
11. **Вопросы и ответы:**
    - *В: Что будет, если два кассира одновременно продадут последнюю пачку кофе?* → Сейчас работает `CHECK(quantity >= 0)` в PostgreSQL (второй запрос получит отказ), а для высокой конкурентности в продакшене достаточно добавить `.with_for_update()` (pessimistic row lock) при выборке `Inventory`.

---

## Фича 7. История операций (`Operations Audit Log`)

1. **Бизнес-смысл:** Полная прозрачность каждого события в бизнесе: что произошло, где, сколько стоило, как изменились касса и склад.
2. **Пользовательский сценарий:** На `OperationsPage` игрок фильтрует операции по типу, источнику (`manual`/`simulation`/`automation`/`system`), ищет по описанию и кликает `Inspect`, открывая модалку с `balance_before → balance_after` и таблицей `stock_before → stock_after`.
3. **Архитектура:** `OperationsPage.tsx` → `api.getOperations` → `OperationService.list_operations` / `get_operation`.
4. **Файлы:** `backend/app/services/catalog_service.py`, `frontend/src/pages/OperationsPage.tsx`.
5. **Функции:** `OperationService.list_operations`, `get_operation`, `to_response`.
6. **Последовательность:** Серверная фильтрация + сортировка + пагинация (`offset`/`limit`) + `joinedload(Operation.items).joinedload(OperationItem.product)`.
7. **PostgreSQL:** `operations` (индексы `ix_operations_store_created`, `ix_operations_type_created`), `operation_items`.
8. **Проверки и ошибки:** Запрос несуществующего ID → `NotFoundError` (HTTP `404`).
9. **Архитектурные решения:** Операции **immutable** (нет `PUT`/`DELETE` эндпоинтов для истории операций) — это требование аудируемости финансовой системы.

---

## Фичи 8, 9, 10. Финансовый баланс, Выручка/Расходы и Вывод денег владельцем

*(Детальные формулы и код также разобраны в `08_FINANCIAL_LOGIC.md`.)*
- **Баланс:** строго `SUM(finance_transactions.amount)` (`FinanceService.get_cash_balance`).
- **Выручка, COGS, Валовая прибыль, OpEx, Чистая прибыль:** `FinanceService.get_summary` + `get_cogs`.
- **Вывод денег владельцем:** отдельный эндпоинт `POST /api/v1/finance/withdrawals` → `FinanceService.record_owner_withdrawal` → создаёт `Operation(type='owner_withdrawal')` и `FinanceTransaction(type='owner_withdrawal', amount=-amt)`. Уменьшает `cash_balance`, отображается в отдельной KPI-карточке `Owner Withdrawals`, **НЕ уменьшает `net_profit`**, но учитывается в балансовом тождестве `Assets = Initial Capital + Net Profit - Owner Withdrawals`.
- **6-пунктовая сверка (`GET /api/v1/finance/reconcile`):** проверяет начальный капитал, сумму леджера, соответствие выручки строкам чеков, COGS, отсутствие отрицательных остатков + баланс единиц (`bought - sold == in_stock`), и бухгалтерское уравнение `Assets = Equity`.

---

## Фича 11. Развитие бизнеса (`Business Progression`)

1. **Бизнес-смысл:** Игровая мотивация роста: `Street Stall` (Lvl 1) → `Neighborhood Shop` (Lvl 2) → `Retail Chain` (Lvl 3).
2. **Условия перехода (`progression_service.py`):**
   - В `Shop`: Revenue ≥ \$400, Sales ≥ 15, Net Profit ≥ \$100, Cash ≥ \$500, Days ≥ 3.
   - В `Chain`: Revenue ≥ \$1200, Sales ≥ 45, Net Profit ≥ \$320, Cash ≥ \$900, Days ≥ 7.
3. **Эффект апгрейда (`upgrade_stage`):** обновляет `BusinessState.stage`, повышает `level` и `store_type` главного магазина, увеличивает трафик (`1.35x` / `1.55x`), визуально перестраивает `StoreWorldCanvas` и в Stage 3 открывает кнопку создания новых филиалов.

---

## Фича 12. Поиск, фильтрация, сортировка и пагинация

- **Реализовано на сервере (SQL)**, а не в памяти браузера, чтобы таблицы оставались быстрыми при тысячах операций!
- **Где работает:**
  - `GET /api/v1/products`: `search` (`ilike` по `name`/`sku`/`category`), `category`, `supplier_id`, `sort_by` (через безопасный whitelist `sort_map`), `sort_dir`, `page`, `page_size`.
  - `GET /api/v1/inventory`: `store_id`, `search`, `category`, `stock_status` (`out`/`low`/`in_stock`), `sort_by`, `sort_dir`, `page`, `page_size`.
  - `GET /api/v1/operations`: `store_id`, `operation_type`, `source`, `search`, `sort_by`, `sort_dir`, `page`, `page_size`.
- **Безопасность сортировки:** `sort_col = sort_map.get(sort_by, Product.name)` — защита от подстановки произвольных имён колонок.

---

## Фичи 13, 14, 15. Генерация игровых дней, Автоматизация закупок, Адаптация спроса

*(Глубочайший разбор алгоритмов, формул и edge-cases вынесен в отдельный документ `09_AUTOMATION_AND_ADAPTATION.md`.)*
- **Симуляция (`SimulationService.run_days`):** детерминированный `random.Random(seed)`, лимит 30 дней / 2000 операций, все продажи идут строго через `SalesService`, аренда списывается безопасно (`min(avail_cash, daily_cost)` — касса никогда не уходит в минус).
- **Автоматизация (`AutomationService`):** CRUD правил (`UNIQUE(store_id, product_id)`), делегирование в `PurchaseService`, защита `processed_pairs`, логирование `EXECUTED` и `FAILED` (при нехватке денег).
- **Адаптация спроса (`DemandAdaptationService`):** честная статистическая формула экспоненциального сглаживания $D_{\text{new}} = \alpha A + (1 - \alpha) D_{\text{old}}$ ($\alpha = 0.30$), клампинг `[0.50, 40.00]`, история в `demand_adaptation_logs`, неразрушающий сброс `reset_demand`.

---

## Фича 16. Сохранение прогресса (`Persistence`)

- **Двойное подтверждение:** все данные хранятся в **PostgreSQL 16** внутри постоянного Docker volume `shop_tycoon_pgdata` (или в облаке Neon).
- **Проверено двумя способами:**
  1. Автотест `test_data_persistence_across_restart` (закрывает `Engine #1`, открывает новый `Engine #2` и сверяет сохранённые продажи и остатки).
  2. Живой тест `docker compose down` + `docker compose up -d db` — все 86 операций и баланс \$1595.10 полностью сохранились.

---

## Фича 17. Работа с несколькими магазинами (`Multi-Store & Network Analytics`)

- После достижения Stage 3 (`chain`) игрок открывает до 5 филиалов (`POST /api/v1/stores`).
- У каждого филиала **независимые**: касса (`finance_transactions.store_id`), остатки (`inventories.store_id`), операции (`operations.store_id`), правила автоматизации (`automation_rules.store_id`) и профили спроса (`demand_profiles.store_id`).
- В `AppLayout` можно переключить весь интерфейс на «All Stores» или конкретный филиал; в `ProgressionPage` работает таблица `Retail Network Analytics` (`GET /api/v1/progression/network`) со сравнением всех точек.
- Полная изоляция доказана автотестом `test_business_progression_and_multi_store_isolation`.
