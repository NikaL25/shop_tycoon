# 06. Полный каталог REST API и цепочки потоков данных (`06_API_AND_DATA_FLOW.md`)

> **Зачем нужен этот раздел:** Самый сильный навык на защите проекта — не перечислять файлы по отдельности, а **провести интервьюера за руку по всей вертикали**: от клика по кнопке в React до транзакции в PostgreSQL и обновления графика на экране.

---

## 1. Полная таблица всех REST API эндпоинтов (`/api/v1`)

| Группа | Метод | Путь | Роутер | Сервис / метод | HTTP-код |
|---|---|---|---|---|---|
| Health | `GET` | `/api/v1/health` | `main.py` | `health_check()` | 200 |
| Stores | `GET` | `/api/v1/stores` | `api/catalog.py` | `StoreService.list_stores` | 200 |
| Stores | `POST` | `/api/v1/stores` | `api/catalog.py` | `StoreService.create_store` | 201 |
| Stores | `GET` | `/api/v1/stores/{store_id}` | `api/catalog.py` | `StoreService.get_store` | 200 |
| Stores | `PATCH` | `/api/v1/stores/{store_id}` | `api/catalog.py` | `StoreService.update_store` | 200 |
| Suppliers | `GET` | `/api/v1/suppliers` | `api/catalog.py` | `ProductService.list_suppliers` | 200 |
| Products | `GET` | `/api/v1/products` | `api/catalog.py` | `ProductService.list_products` | 200 |
| Products | `POST` | `/api/v1/products` | `api/catalog.py` | `ProductService.create_product` | 201 |
| Products | `PATCH` | `/api/v1/products/{product_id}` | `api/catalog.py` | `ProductService.update_product` | 200 |
| Inventory | `GET` | `/api/v1/inventory` | `api/catalog.py` | `InventoryService.list_inventory` | 200 |
| Purchases | `POST` | `/api/v1/purchases` | `api/operations_finance.py` | `PurchaseService.execute_purchase` | 201 |
| Sales | `POST` | `/api/v1/sales` | `api/operations_finance.py` | `SalesService.execute_sale` | 201 |
| Operations | `GET` | `/api/v1/operations` | `api/operations_finance.py` | `OperationService.list_operations` | 200 |
| Operations | `GET` | `/api/v1/operations/{id}` | `api/operations_finance.py` | `OperationService.get_operation` | 200 |
| Finance | `GET` | `/api/v1/finance/summary` | `api/operations_finance.py` | `FinanceService.get_summary` | 200 |
| Finance | `GET` | `/api/v1/finance/transactions` | `api/operations_finance.py` | `FinanceService.list_transactions` | 200 |
| Finance | `GET` | `/api/v1/finance/daily` | `api/operations_finance.py` | `FinanceService.get_daily_series` | 200 |
| Finance | `GET` | `/api/v1/finance/reconcile` | `api/operations_finance.py` | `FinanceService.reconcile` | 200 |
| Finance | `POST` | `/api/v1/finance/expenses` | `api/operations_finance.py` | `FinanceService.record_operating_expense` | 201 |
| Finance | `POST` | `/api/v1/finance/withdrawals` | `api/operations_finance.py` | `FinanceService.record_owner_withdrawal` | 201 |
| Simulation | `POST` | `/api/v1/simulation/run` | `api/gameplay.py` | `SimulationService.run_days` | 200 |
| Simulation | `GET` | `/api/v1/simulation/days` | `api/gameplay.py` | `SimulationService.list_days` | 200 |
| Automation | `GET` | `/api/v1/automation/rules` | `api/gameplay.py` | `AutomationService.list_rules` | 200 |
| Automation | `POST` | `/api/v1/automation/rules` | `api/gameplay.py` | `AutomationService.create_rule` | 201 |
| Automation | `PATCH` | `/api/v1/automation/rules/{id}` | `api/gameplay.py` | `AutomationService.update_rule` | 200 |
| Automation | `DELETE` | `/api/v1/automation/rules/{id}` | `api/gameplay.py` | `AutomationService.delete_rule` | 200 |
| Automation | `POST` | `/api/v1/automation/check` | `api/gameplay.py` | `AutomationService.run_check` | 200 |
| Automation | `GET` | `/api/v1/automation/logs` | `api/gameplay.py` | `AutomationService.list_logs` | 200 |
| Demand | `GET` | `/api/v1/demand/profiles` | `api/gameplay.py` | `DemandAdaptationService.list_profiles` | 200 |
| Demand | `GET` | `/api/v1/demand/logs` | `api/gameplay.py` | `DemandAdaptationService.list_logs` | 200 |
| Demand | `POST` | `/api/v1/demand/adapt` | `api/gameplay.py` | `DemandAdaptationService.adapt_demand` | 200 |
| Demand | `POST` | `/api/v1/demand/reset` | `api/gameplay.py` | `DemandAdaptationService.reset_demand` | 200 |
| Progression | `GET` | `/api/v1/progression/status` | `api/gameplay.py` | `ProgressionService.get_status` | 200 |
| Progression | `POST` | `/api/v1/progression/upgrade` | `api/gameplay.py` | `ProgressionService.upgrade_stage` | 200 |
| Progression | `GET` | `/api/v1/progression/network` | `api/gameplay.py` | `ProgressionService.get_network_analytics` | 200 |

---

## 2. Полные сквозные цепочки (End-to-End Data Flow)

### Цепочка 1: Оптовая закупка у поставщика
```text
PurchasesPage.tsx (кнопка "Confirm & Receive Delivery" → ConfirmDialog)
  ↓ Event Handler: submitOrder()
  ↓ Custom Hook: useCreatePurchase() [frontend/src/hooks/useShopData.ts]
  ↓ API Service: api.createPurchase({ store_id, supplier_id, items, description }) [frontend/src/services/api.ts]
  ↓ HTTP Request: POST /api/v1/purchases (JSON) → Vite proxy → FastAPI :8000
  ↓ FastAPI Endpoint: create_purchase(payload: PurchaseCreate, db=Depends(get_db)) [backend/app/api/operations_finance.py]
  ↓ Pydantic Schema: PurchaseCreate + LineItemInput (проверка qty > 0, len(items) >= 1) [backend/app/schemas/operations.py]
  ↓ Business Service: PurchaseService.execute_purchase(...) [backend/app/services/purchase_service.py]
      ├─ Проверка магазина и товаров
      ├─ Расчёт total_cost строго через Decimal (to_money)
      ├─ Проверка кассы через FinanceService.get_cash_balance(db, store_id)
      └─ with db.begin_nested():
           ├─ INSERT operations (operation_type='purchase')
           ├─ UPDATE inventories (quantity += qty, пересчёт avg_unit_cost)
           ├─ INSERT operation_items (unit_price, unit_cost_snapshot, stock_before/after)
           └─ INSERT finance_transactions (type='purchase_payment', amount=-total_cost)
  ↓ PostgreSQL 16: COMMIT транзакции
  ↓ HTTP Response: 201 Created (OperationResponse JSON)
  ↓ Frontend Update:
      ├─ onSuccess в useCreatePurchase → qc.invalidateQueries() (обновляются баланс, склад, полки StoreWorldCanvas, сверка)
      └─ onSuccess в PurchasesPage → setCart({}), setConfirmOpen(false), notify('success', ...)
```

---

### Цепочка 2: Ручная продажа на кассе (POS) и защита от нехватки товара
```text
SalesPage.tsx (кнопка "Complete Customer Sale")
  ↓ Event Handler: handleCheckout()
  ↓ Custom Hook: useCreateSale() [frontend/src/hooks/useShopData.ts]
  ↓ API Service: api.createSale({ store_id, items, description })
  ↓ HTTP Request: POST /api/v1/sales
  ↓ FastAPI Endpoint: create_sale(payload: SaleCreate, db=Depends(get_db)) [backend/app/api/operations_finance.py]
  ↓ Pydantic Schema: SaleCreate [backend/app/schemas/operations.py]
  ↓ Business Service: SalesService.execute_sale(...) [backend/app/services/sales_service.py]
      ├─ Phase 1 (до любой записи!): суммирование requested_by_product[pid] += qty
      ├─ Проверка Inventory.quantity >= needed_qty по КАЖДОМУ товару
      │   └─ Если не хватает хотя бы 1 шт → raise InsufficientStockError (HTTP 400, 0 изменений в БД!)
      └─ Phase 2: with db.begin_nested():
           ├─ INSERT operations (operation_type='sale')
           ├─ UPDATE inventories (quantity -= qty; если 0 → avg_unit_cost = 0)
           ├─ INSERT operation_items (unit_cost_snapshot = inv.avg_unit_cost!)
           └─ INSERT finance_transactions (type='sale_income', amount=+total_revenue)
  ↓ PostgreSQL 16: COMMIT
  ↓ HTTP Response: 201 Created (или 400 INSUFFICIENT_STOCK через exceptions.py)
  ↓ Frontend Update: qc.invalidateQueries() + зелёный или красный Toast
```

---

### Цепочка 3: Генерация игровых дней (Симуляция)
```text
DashboardPage.tsx (или SalesPage.tsx) → кнопка "Simulate 3 Days"
  ↓ Event Handler: handleSimulate() / handleBatchSim()
  ↓ Custom Hook: useRunSimulation() [hooks/useShopData.ts]
  ↓ API Service: api.runSimulation({ days, seed, run_automation_daily: true })
  ↓ HTTP Request: POST /api/v1/simulation/run
  ↓ FastAPI Endpoint: run_simulation(payload: SimulationRunRequest, db=Depends(get_db)) [api/gameplay.py]
  ↓ Business Service: SimulationService.run_days(...) [services/simulation_service.py]
      ├─ Изолированный rng = random.Random(seed_used)
      ├─ Цикл по дням:
      │    ├─ business_state.current_day += 1, INSERT game_days
      │    ├─ Для каждого активного Store:
      │    │    ├─ Чтение DemandProfile (веса current_demand * level_multiplier)
      │    │    ├─ Генерация покупателей и корзин (1–3 товара)
      │    │    ├─ Наличие на складе → вызов SalesService.execute_sale(..., source='simulation', commit=False)
      │    │    ├─ Отсутствие товара → missed_sales += 1 + missed_by_product
      │    │    └─ Дневная аренда → FinanceService.record_operating_expense(..., commit=False)
      │    ├─ db.commit() (фиксация дня целиком)
      │    └─ Если run_automation_daily=True → AutomationService.run_check(db, game_day_id=game_day.id)
  ↓ PostgreSQL 16: сохранены game_days, operations, operation_items, finance_transactions, automation_logs
  ↓ HTTP Response: 200 OK (SimulationRunResponse)
  ↓ Frontend Update: qc.invalidateQueries() → перерисовываются BarChart, AreaChart, StoreWorldCanvas, KPI, Progress Bar
```

---

### Цепочка 4: Вывод прибыли владельцем и 6-пунктовая сверка
```text
FinancePage.tsx → кнопка "Take Owner Payout" → Modal → форма handleWithdraw()
  ↓ Custom Hook: useCreateWithdrawal()
  ↓ API Service: api.createOwnerWithdrawal({ store_id, amount, description })
  ↓ HTTP Request: POST /api/v1/finance/withdrawals
  ↓ FastAPI Endpoint: create_owner_withdrawal(...) [api/operations_finance.py]
  ↓ Business Service: FinanceService.record_owner_withdrawal(...) [services/finance_service.py]
      ├─ Проверка cash_balance >= amount (иначе InsufficientFundsError)
      ├─ INSERT operations (type='owner_withdrawal')
      └─ INSERT finance_transactions (type='owner_withdrawal', amount=-amount)
  ↓ PostgreSQL 16: COMMIT
  ↓ Frontend Update: qc.invalidateQueries() автоматически перезапрашивает:
      ├─ GET /api/v1/finance/summary → cash_balance↓, owner_withdrawals↑, net_profit БЕЗ ИЗМЕНЕНИЙ
      └─ GET /api/v1/finance/reconcile → FinanceService.reconcile() проверяет 6 инвариантов → "ALL CHECKS PASSED"
```

---

### Цепочка 5: Автоматизация закупок (ручной или дневной запуск)
```text
AutomationPage.tsx → кнопка "Run Rules Check Now"
  ↓ Inline useMutation → api.runAutomationCheck(selectedStoreId)
  ↓ HTTP Request: POST /api/v1/automation/check
  ↓ FastAPI Endpoint: run_automation_check(...) [api/gameplay.py]
  ↓ Business Service: AutomationService.run_check(...) [services/automation_service.py]
      ├─ SELECT активные AutomationRule
      ├─ Защита от дублей в одном проходе: processed_pairs.add((store_id, product_id))
      ├─ Если Inventory.quantity < rule.minimum_quantity:
      │    ├─ try: PurchaseService.execute_purchase(..., source='automation') → INSERT AutomationLog(status='EXECUTED')
      │    └─ except InsufficientFundsError: INSERT AutomationLog(status='FAILED', message=exc.message)
  ↓ PostgreSQL 16: COMMIT
  ↓ Frontend Update: invalidateAll() → обновляются таблицы Rules, Execution History, Inventory, Cash Balance
```

---

### Цепочка 6: Адаптация спроса и сброс к базовому прогнозу
```text
DemandPage.tsx → кнопка "Adapt Forecasts Now" (alpha=0.30, lookback_days=5)
  ↓ useMutation → api.adaptDemand({ store_id, alpha, lookback_days })
  ↓ HTTP Request: POST /api/v1/demand/adapt
  ↓ FastAPI Endpoint: adapt_demand(...) [api/gameplay.py]
  ↓ Business Service: DemandAdaptationService.adapt_demand(...) [services/demand_service.py]
      ├─ SELECT последние N GameDay
      ├─ Для каждого DemandProfile:
      │    ├─ SELECT SUM(operation_items.quantity) проданных единиц за эти дни
      │    ├─ actual_daily = total_sold / period_days
      │    ├─ D_new = clamp(alpha * actual_daily + (1 - alpha) * D_old, min_demand, max_demand)
      │    ├─ UPDATE demand_profiles (прошлые operations НЕ ТРОГАЕМ!)
      │    └─ INSERT demand_adaptation_logs (с текстовой причиной reason)
  ↓ PostgreSQL 16: COMMIT
  ↓ Frontend Update: invalidateAll() → обновляются график Baseline vs Adapted и таблица логов
```

---

### Цепочка 7: Повышение этапа бизнеса и открытие второго филиала
```text
ProgressionPage.tsx → "Upgrade to Retail Chain" → POST /api/v1/progression/upgrade
  ↓ ProgressionService.upgrade_stage() проверяет все 5 условий (revenue, sales, net_profit, cash, days)
  ↓ UPDATE business_state (stage='chain'), UPDATE stores[0] (level=3, store_type='chain_branch')
  ↓ Кнопка "Open New Store Branch" разблокируется!
  ↓ Форма handleCreateBranch() → useCreateStore() → POST /api/v1/stores
  ↓ StoreService.create_store():
      ├─ Проверка state.stage == 'chain' и stores_count < 5
      ├─ INSERT stores (level=3, initial_capital)
      ├─ INSERT operations (type='initial_capital') + INSERT finance_transactions (+initial_capital)
      └─ Цикл по всем Product → INSERT inventories (qty=0) + INSERT demand_profiles
  ↓ PostgreSQL 16: COMMIT → новый филиал появляется в выпадающем списке AppLayout и в Network Analytics
```
