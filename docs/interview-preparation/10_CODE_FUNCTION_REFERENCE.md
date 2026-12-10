# 10. Справочник ключевых функций, классов и хуков (`10_CODE_FUNCTION_REFERENCE.md`)

> Быстрая шпаргалка по сигнатурам, аргументам, возвращаемым значениям и внутреннему устройству всех главных функций проекта.

---

## 1. Backend — Core & Database

| Модуль | Функция / Класс | Сигнатура | Что делает и что возвращает |
|---|---|---|---|
| `core/config.py` | `normalize_postgres_url` | `(raw_url: str, *, field_name="DATABASE_URL") -> str` | Запрещает `sqlite://`, конвертирует `postgres://`/`postgresql://` → `postgresql+psycopg://`, добавляет `sslmode=require` для `.neon.tech` |
| `core/config.py` | `mask_database_url` | `(raw_url: str) -> str` | Заменяет пароль на `***` для безопасного логирования |
| `core/decimal_utils.py` | `to_money` / `to_unit_cost` / `to_demand` | `(value: Decimal \| int \| str) -> Decimal` | Округляет `ROUND_HALF_UP` до 2 / 4 / 2 знаков после запятой |
| `core/exceptions.py` | `register_exception_handlers` | `(app: FastAPI) -> None` | Вешает 5 глобальных обработчиков (`AppError`, `RequestValidationError`, `IntegrityError`, `SQLAlchemyError`, `Exception`) |
| `database/session.py` | `create_db_engine` | `(database_url: str \| None = None) -> Engine` | Создаёт SQLAlchemy Engine для PostgreSQL с `pool_pre_ping=True`, `pool_recycle=300`, `pool_size=5`, `max_overflow=10` |
| `database/session.py` | `verify_database_connection` | `(target_engine=None, *, retries=5, delay_seconds=1.0) -> None` | Выполняет `SELECT 1` с ретраями; при недоступности БД бросает понятный `RuntimeError` без пароля |
| `database/session.py` | `verify_schema_migrated` | `(target_engine=None) -> None` | Проверяет через `inspect(eng)` наличие таблиц Alembic |
| `database/session.py` | `get_db` | `() -> Generator[Session, None, None]` | FastAPI DI-генератор: открывает и гарантированно закрывает `Session` |
| `database/seed.py` | `seed_initial_data` | `(db: Session, initial_capital=Decimal("1500.00")) -> Store` | Идемпотентно создаёт стартовый `Sunrise Corner Stall`, 3 поставщика, 10 товаров, капитал и стартовую поставку |

---

## 2. Backend — Бизнес-сервисы

| Сервис | Метод | Аргументы | Возвращает | Ключевые шаги и исключения |
|---|---|---|---|---|
| `FinanceService` | `get_cash_balance` | `(db, store_id=None)` | `Decimal` | `COALESCE(SUM(finance_transactions.amount), 0)` |
| `FinanceService` | `get_inventory_value` | `(db, store_id=None)` | `Decimal` | Сумма `quantity * avg_unit_cost` по `inventories` |
| `FinanceService` | `get_cogs` | `(db, store_id=None)` | `Decimal` | Сумма `quantity * unit_cost_snapshot` по `operation_items` продаж |
| `FinanceService` | `get_summary` | `(db, store_id=None)` | `FinanceSummaryResponse` | Группирует `finance_transactions`, считает P&L, маржу, визиты |
| `FinanceService` | `record_operating_expense` | `(db, store_id, amount, description, *, source="manual", game_day_id=None, commit=True)` | `Operation` | Проверяет кассу (`InsufficientFundsError`), пишет `Operation` + `FinanceTransaction(-amt)` |
| `FinanceService` | `record_owner_withdrawal` | `(db, store_id, amount, description)` | `Operation` | Проверяет кассу (`InsufficientFundsError`), пишет вывод отдельно от P&L |
| `FinanceService` | `reconcile` | `(db, store_id=None)` | `FinanceReconciliationResponse` | Запускает 6 инвариантов сверки, возвращает `is_balanced` и список проверок |
| `PurchaseService` | `execute_purchase` | `(db, *, store_id, items, supplier_id=None, description=None, source="manual", game_day_id=None, commit=True)` | `Operation` | Проверяет кассу (`InsufficientFundsError`), обновляет остатки и `avg_unit_cost` в `begin_nested()` |
| `SalesService` | `execute_sale` | `(db, *, store_id, items, description=None, source="manual", game_day_id=None, commit=True)` | `Operation` | Агрегирует `requested_by_product`, проверяет остаток (`InsufficientStockError`), списывает со снимком `unit_cost_snapshot` в `begin_nested()` |
| `SimulationService` | `run_days` | `(db, *, days=1, seed=None, run_automation_daily=True)` | `SimulationRunResponse` | Локальный `random.Random(seed)`, покупки через `SalesService`, аренда, автопроверка правил |
| `AutomationService` | `run_check` | `(db, *, store_id=None, game_day_id=None)` | `AutomationCheckResponse` | Дедупликация `processed_pairs`, вызов `PurchaseService`, лог `EXECUTED`/`FAILED` |
| `DemandAdaptationService` | `adapt_demand` | `(db, *, store_id=None, alpha=None, lookback_days=5)` | `DemandAdaptResponse` | $D_{\text{new}} = \alpha A + (1-\alpha) D_{\text{old}}$, clamping, лог |
| `DemandAdaptationService` | `reset_demand` | `(db, *, store_id=None, product_id=None)` | `DemandResetResponse` | Возврат `current_demand = base_demand` без удаления истории |
| `ProgressionService` | `get_status` / `upgrade_stage` | `(db)` | `ProgressionStatusResponse` | Расчёт 5 условий перехода, апгрейд `kiosk → shop → chain` (`BusinessRuleError` при невыполнении) |
| `ProgressionService` | `get_network_analytics` | `(db)` | `NetworkAnalyticsResponse` | Агрегация финансов и остатков по всем филиалам |
| `StoreService` | `create_store` | `(db, payload: StoreCreate)` | `StoreResponse` | Только в `stage='chain'`, лимит 5, создаёт капитал + `Inventory` + `DemandProfile` |
| `ProductService` | `create_product` | `(db, payload: ProductCreate)` | `ProductResponse` | Создаёт товар и инициализирует `Inventory=0` + `DemandProfile` во всех магазинах |
| `InventoryService` | `list_inventory` | `(db, *, store_id, search, category, stock_status, sort_by, sort_dir, page, page_size)` | `PaginatedResponse[InventoryItemResponse]` | Серверные фильтры, сортировка по whitelist, пагинация |
| `OperationService` | `list_operations` / `get_operation` | `(db, ...)` | `PaginatedResponse[OperationResponse]` / `OperationResponse` | `joinedload` против N+1, считает `balance_delta` |

---

## 3. Backend — Скрипт миграции (`backend/scripts/migrate_sqlite_to_postgres.py`)

- `read_sqlite_data(sqlite_path)` — открывает SQLite через URI `?mode=ro`, читает 13 таблиц, конвертирует типы через `convert_row`, считает эталонную `Decimal`-сумму `finance_transactions`.
- `sync_postgres_sequences(pg_conn)` — для каждой таблицы с `id` вызывает `pg_get_serial_sequence` + `setval(..., MAX(id), true)`.
- `get_postgres_counts(pg_engine)` — считает строки по всем 13 таблицам и сумму кассы в PostgreSQL для сверки.
- `write_report(...)` — генерирует `docs/DATABASE_MIGRATION_REPORT.md`.

---

## 4. Frontend — Ключевые модули и хуки

| Файл | Экспорт | Назначение |
|---|---|---|
| `services/api.ts` | `request<T>(path, init)` | Единая обёртка над `fetch`, кидает `ApiClientError(message, code, status, details)` |
| `services/api.ts` | `api` | Объект из 25 типизированных методов к `/api/v1/*` |
| `hooks/useShopData.ts` | `useInvalidateAll()` | Возвращает коллбек `() => qc.invalidateQueries()` |
| `hooks/useShopData.ts` | `useStores`, `useFinanceSummary`, `useReconciliation`, `useProgression`, `useDailyFinance`, `useNetworkAnalytics` | `useQuery`-хуки с реактивными ключами `['finance', 'summary', storeId ?? 'all']` |
| `hooks/useShopData.ts` | `useCreatePurchase`, `useCreateSale`, `useRunSimulation`, `useCreateWithdrawal`, `useCreateExpense`, `useUpgradeStage`, `useCreateStore` | `useMutation`-хуки, автоматически инвалидирующие кэш при `onSuccess` |
| `components/common/ToastProvider.tsx` | `ToastProvider`, `useToast` | Контекст уведомлений с автозакрытием через 4800 мс |
| `components/store/StoreWorldCanvas.tsx` | `StoreWorldCanvas` | Интерактивный SVG-магазин с эволюцией уровней и инспектором полок |
| `utils/format.ts` | `formatMoney`, `formatSignedMoney`, `formatDateTime`, `formatOperationType`, `formatStoreType`, `getProductEmoji` | Форматирование значений для отображения без изменения бизнес-данных |
