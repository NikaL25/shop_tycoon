# 00. Полная карта проекта Shop Tycoon (`00_PROJECT_MAP.md`)

> **Как пользоваться этим документом:** Это твой «рентген» всего репозитория. Если на собеседовании спросят «Где лежит логика закупки?», «Кто вызывает `SalesService`?» или «Что делает `AppLayout.tsx`?», ты найдёшь точный ответ здесь за 3 секунды.
>
> **Шкала важности для собеседования:**
> - **КРИТИЧЕСКАЯ (★★★★★)** — спросят почти гарантированно, нужно знать строчка за строчкой.
> - **ВЫСОКАЯ (★★★★)** — спросят при углублении в слой (Frontend / Backend / DB).
> - **СРЕДНЯЯ (★★★)** — достаточно понимать назначение и связи.
> - **БАЗОВАЯ (★★)** — инфраструктура и вспомогательные файлы.

---

## 1. Общая структура репозитория

```text
shop-tycoon/
├── docker-compose.yml              # Docker PostgreSQL 16 + профиль full для backend
├── .env.example                    # Шаблон переменных Docker Compose
├── .gitignore                      # Исключения Git (.env, .db, .venv, node_modules, backups/)
├── README.md                       # Главная инструкция запуска и презентация проекта
├── PROJECT_PLAN.md                 # План разработки и матрица рисков
├── DEVELOPMENT_CHECKLIST.md        # Чек-лист готовности
├── scripts/
│   └── demo.py                     # Воспроизводимый CLI-демо-сценарий (9 шагов)
├── screenshots/                    # 9 реальных скриншотов UI (desktop + mobile)
├── docs/                           # Архитектура, БД, рефакторинг, миграция и этот учебник
├── backend/                        # Python 3.12+ / FastAPI / SQLAlchemy 2.x / PostgreSQL 16
└── frontend/                       # Vite 6 / React 18 / TypeScript / Tailwind v4 / TanStack Query
```

---

## 2. Полная карта Backend (`backend/`)

### 2.1 Конфигурация, инфраструктура и миграции

| Файл | Назначение | Ключевые классы / функции | Связан с | Входные / выходные данные | Бизнес-задача | Важность |
|---|---|---|---|---|---|---|
| `backend/app/main.py` | Точка входа FastAPI, жизненный цикл (`lifespan`), CORS, подключение роутеров | `lifespan`, `create_app`, `health_check`, `app` | `config.py`, `session.py`, `seed.py`, `exceptions.py`, `api/*.py` | HTTP-запросы → JSON-ответы | Запуск API, проверка PostgreSQL и схемы Alembic при старте | ★★★★★ |
| `backend/app/core/config.py` | Централизованная загрузка `.env`, валидация PostgreSQL/Neon URL, маскировка паролей | `Settings`, `normalize_postgres_url`, `mask_database_url`, `settings` | `session.py`, `alembic/env.py`, `main.py`, `demand_service.py`, `simulation_service.py` | Переменные окружения → типизированный объект `settings` | Безопасное переключение Docker ↔ Neon, запрет скрытого fallback на SQLite | ★★★★★ |
| `backend/app/core/decimal_utils.py` | Точная десятичная арифметика для денег, себестоимости и спроса | `to_money`, `to_unit_cost`, `to_demand`, `ZERO`, `TWO_PLACES`, `FOUR_PLACES` | Все `services/*.py`, `seed.py` | `Decimal \| int \| str` → округлённый `Decimal` (`ROUND_HALF_UP`) | Исключение ошибок округления `float` в бухгалтерии | ★★★★★ |
| `backend/app/core/exceptions.py` | Иерархия доменных исключений и глобальные обработчики ошибок FastAPI | `AppError`, `NotFoundError`, `InsufficientFundsError`, `InsufficientStockError`, `BusinessRuleError`, `register_exception_handlers` | `main.py`, все `services/*.py` | Python-исключения → чистый JSON `{"error": {"code", "message", "details"}}` | Безопасные и понятные ошибки пользователю без утечки SQL/стек-трейсов | ★★★★★ |
| `backend/app/database/session.py` | Фабрика SQLAlchemy Engine (`psycopg 3`), `SessionLocal`, DI-генератор `get_db`, проверки старта | `Base`, `create_db_engine`, `verify_database_connection`, `verify_schema_migrated`, `get_db` | `config.py`, `main.py`, все `api/*.py`, `migrate_sqlite_to_postgres.py` | `DATABASE_URL` → пул соединений PostgreSQL (`pool_pre_ping=True`) и `Session` | Стабильное подключение к Docker/Neon и управление сессиями на запрос | ★★★★★ |
| `backend/app/database/seed.py` | Идемпотентное начальное заполнение пустой БД стартовыми данными | `seed_initial_data`, `STARTER_SUPPLIERS`, `STARTER_PRODUCTS` | `main.py`, `tests/conftest.py`, `models/entities.py` | `Session` → создаёт 1 ларёк, 3 поставщика, 10 товаров, капитал \$1500, стартовую поставку | Чтобы новый игрок сразу начинал с живого стартового ларька | ★★★★ |
| `backend/alembic.ini` & `backend/alembic/env.py` | Конфигурация Alembic для PostgreSQL с выбором `DATABASE_URL_UNPOOLED` | `run_migrations_offline`, `run_migrations_online` | `config.py`, `session.py`, `models/entities.py` | `Base.metadata` ↔ схема PostgreSQL | Версионирование схемы БД (включая прямое подключение к Neon) | ★★★★ |
| `backend/alembic/versions/dda50e8fac30_initial_schema.py` | Базовая миграция, создающая все 13 таблиц, FK, CHECK, UNIQUE и индексы | `upgrade()`, `downgrade()` | `alembic/env.py` | DDL-команды PostgreSQL | Воспроизводимое создание всей реляционной схемы | ★★★★ |
| `backend/scripts/migrate_sqlite_to_postgres.py` | Безопасный одноразовый/идемпотентный перенос данных из SQLite в PostgreSQL | `read_sqlite_data`, `convert_row`, `sync_postgres_sequences`, `get_postgres_counts`, `write_report`, `main` | `config.py`, `session.py`, `models/entities.py` | `shop_tycoon.db` (RO) → PostgreSQL + `docs/DATABASE_MIGRATION_REPORT.md` | Перенос 337 записей без потери PK, FK, `Decimal` и с синхронизацией sequences | ★★★★★ |
| `backend/Dockerfile` & `docker-compose.yml` | Контейнеризация PostgreSQL 16 (и опционально backend) | Сервисы `db`, `backend`, volume `shop_tycoon_pgdata` | `.env`, `backend/requirements.txt` | Переменные окружения → работающий PostgreSQL 16 с healthcheck | Воспроизводимая локальная инфраструктура с сохранением данных | ★★★★ |

### 2.2 Модели данных и Pydantic-схемы

| Файл | Назначение | Ключевые классы / функции | Связан с | Входные / выходные данные | Бизнес-задача | Важность |
|---|---|---|---|---|---|---|
| `backend/app/models/entities.py` | Все 13 SQLAlchemy 2.x ORM-моделей с ограничениями целостности | `BusinessState`, `Store`, `Supplier`, `Product`, `Inventory`, `GameDay`, `Operation`, `OperationItem`, `FinanceTransaction`, `AutomationRule`, `AutomationLog`, `DemandProfile`, `DemandAdaptationLog`, `utcnow` | `session.py`, все `services/*.py`, `alembic/env.py` | Строки PostgreSQL ↔ Python-объекты | Реляционная модель магазина, склада, финансов и игровых систем | ★★★★★ |
| `backend/app/schemas/common.py` | Обобщённая пагинация и простые текстовые ответы | `PaginatedResponse[T]`, `MessageResponse` | `api/*.py`, `catalog_service.py`, `finance_service.py` | Списки моделей → JSON с `items`, `total`, `page`, `total_pages` | Единый формат пагинации таблиц | ★★★ |
| `backend/app/schemas/store.py` | Контракты магазинов и поставщиков | `StoreCreate`, `StoreUpdate`, `StoreResponse`, `SupplierResponse` | `api/catalog.py`, `catalog_service.py` | JSON создания/обновления магазина → ответ с живым балансом и остатками | Валидация открытия филиалов | ★★★ |
| `backend/app/schemas/product.py` | Контракты каталога и складских остатков | `ProductCreate` (с валидатором маржи), `ProductUpdate`, `ProductResponse`, `InventoryItemResponse` | `api/catalog.py`, `catalog_service.py` | JSON товара → валидация `sell > buy`, расчёт `profit_margin` | Предотвращение создания убыточных товаров | ★★★★ |
| `backend/app/schemas/operations.py` | Контракты закупок, продаж, расходов, выводов и журнала операций | `LineItemInput`, `PurchaseCreate`, `SaleCreate`, `OperatingExpenseCreate`, `OwnerWithdrawalCreate`, `OperationItemResponse`, `OperationResponse` | `api/operations_finance.py`, `purchase_service.py`, `sales_service.py`, `catalog_service.py` | Массивы позиций корзины → детальная операция с `balance_before/after` и `stock_before/after` | Строгая типизация всех торговых и денежных операций | ★★★★ |
| `backend/app/schemas/finance.py` | Контракты финансовой сводки, транзакций, графиков и сверки | `FinanceSummaryResponse`, `FinanceTransactionResponse`, `ReconciliationCheckItem`, `FinanceReconciliationResponse`, `DailyFinancePoint` | `api/operations_finance.py`, `finance_service.py` | Агрегаты из БД → JSON для дашборда и 6-пунктового аудита | Прозрачная финансовая отчётность | ★★★★ |
| `backend/app/schemas/gameplay.py` | Контракты симуляции, автоматизации, адаптации спроса и прогрессии | `SimulationRunRequest/Response`, `GameDayResponse`, `AutomationRuleCreate/Update/Response`, `AutomationLogResponse`, `AutomationCheckResponse`, `DemandProfileResponse`, `DemandAdaptRequest/Response`, `DemandResetRequest/Response`, `ProgressionStatusResponse`, `NetworkAnalyticsResponse` | `api/gameplay.py`, `simulation/automation/demand/progression_service.py` | Параметры игровых систем → структурированные отчёты | Единый контракт для всех игровых механик | ★★★★ |

### 2.3 Бизнес-сервисы (`backend/app/services/`)

| Файл | Назначение | Ключевые классы / методы | Кто вызывает | Таблицы БД | Бизнес-задача | Важность |
|---|---|---|---|---|---|---|
| `finance_service.py` | Главный бухгалтерский модуль и 6-пунктовая сверка | `FinanceService`: `get_cash_balance`, `get_inventory_value`, `get_cogs`, `get_summary`, `record_operating_expense`, `record_owner_withdrawal`, `list_transactions`, `get_daily_series`, `reconcile` | `api/operations_finance.py`, `purchase_service.py`, `sales_service.py`, `simulation_service.py`, `progression_service.py`, `catalog_service.py` | `finance_transactions`, `operations`, `operation_items`, `inventories`, `stores`, `game_days` | Точный расчёт кассы, P&L, выводов владельца и аудит сходимости | ★★★★★ |
| `purchase_service.py` | Атомарные закупки у поставщиков | `PurchaseService.execute_purchase` | `api/operations_finance.py`, `automation_service.py` | `stores`, `products`, `suppliers`, `inventories`, `operations`, `operation_items`, `finance_transactions` | Проверка кассы, увеличение остатка, пересчёт средневзвешенной себестоимости | ★★★★★ |
| `sales_service.py` | Атомарные продажи покупателям | `SalesService.execute_sale` | `api/operations_finance.py`, `simulation_service.py` | `stores`, `products`, `inventories`, `operations`, `operation_items`, `finance_transactions` | Проверка остатков по всей корзине до записи, списание, снимок COGS | ★★★★★ |
| `simulation_service.py` | Воспроизводимая генерация игровых дней | `SimulationService`: `run_days`, `list_days` | `api/gameplay.py` | `business_state`, `game_days`, `stores`, `demand_profiles`, `inventories` + делегирует в `SalesService`, `FinanceService`, `AutomationService` | Генерация потока покупателей с `seed`, учёт упущенного спроса и дневной аренды | ★★★★★ |
| `automation_service.py` | Правила автозаказа при низком остатке | `AutomationService`: `list_rules`, `create_rule`, `update_rule`, `delete_rule`, `list_logs`, `run_check` | `api/gameplay.py`, `simulation_service.py` | `automation_rules`, `automation_logs`, `inventories` + делегирует в `PurchaseService` | Автопополнение без дублирования логики закупки и с логированием отказов | ★★★★★ |
| `demand_service.py` | Адаптация прогноза спроса (экспоненциальное сглаживание) | `DemandAdaptationService`: `list_profiles`, `list_logs`, `adapt_demand`, `reset_demand` | `api/gameplay.py` | `demand_profiles`, `demand_adaptation_logs`, `game_days`, `operations`, `operation_items` | Корректировка будущего спроса по фактическим продажам + неразрушающий сброс | ★★★★★ |
| `progression_service.py` | Этапы развития бизнеса и аналитика сети | `ProgressionService`: `get_status`, `upgrade_stage`, `get_network_analytics` | `api/gameplay.py` | `business_state`, `stores`, `inventories` + `FinanceService` | Переход Ларёк → Магазин → Торговая сеть, сводка по филиалам | ★★★★ |
| `catalog_service.py` | CRUD магазинов, товаров, поставщиков, склада и операций | `StoreService`, `ProductService`, `InventoryService`, `OperationService` | `api/catalog.py`, `api/operations_finance.py` | `stores`, `suppliers`, `products`, `inventories`, `demand_profiles`, `operations`, `operation_items`, `finance_transactions` | Поиск, фильтрация, сортировка, пагинация, открытие филиалов | ★★★★ |

### 2.4 REST API роутеры и тесты

| Файл | Назначение | Эндпоинты / тесты | Связан с | Важность |
|---|---|---|---|---|
| `backend/app/api/catalog.py` | Маршруты магазинов, поставщиков, товаров и склада | `GET/POST /stores`, `GET/PATCH /stores/{id}`, `GET /suppliers`, `GET/POST /products`, `PATCH /products/{id}`, `GET /inventory` | `catalog_service.py`, `session.py` | ★★★★ |
| `backend/app/api/operations_finance.py` | Маршруты закупок, продаж, журнала и финансов | `POST /purchases`, `POST /sales`, `GET /operations`, `GET /operations/{id}`, `GET /finance/summary`, `GET /finance/transactions`, `GET /finance/daily`, `GET /finance/reconcile`, `POST /finance/expenses`, `POST /finance/withdrawals` | `purchase_service.py`, `sales_service.py`, `finance_service.py`, `catalog_service.py` | ★★★★★ |
| `backend/app/api/gameplay.py` | Маршруты симуляции, автоматизации, спроса и роста | `POST /simulation/run`, `GET /simulation/days`, `GET/POST/PATCH/DELETE /automation/rules`, `POST /automation/check`, `GET /automation/logs`, `GET /demand/profiles`, `GET /demand/logs`, `POST /demand/adapt`, `POST /demand/reset`, `GET /progression/status`, `POST /progression/upgrade`, `GET /progression/network` | `simulation/automation/demand/progression_service.py` | ★★★★★ |
| `backend/tests/conftest.py` | Фикстуры Pytest для изолированной PostgreSQL БД `shop_tycoon_test` | `_ensure_test_database_exists`, `truncate_all_tables`, `test_db_url`, `pg_engine`, `db_session`, `client` | `alembic`, `main.py`, `seed.py` | ★★★★ |
| `backend/tests/test_core_commerce_and_finance.py` | 9 тестов коммерции, атомарности, финансов, валидации Neon и персистентности | Проверка закупки, продажи, отката, вывода, фильтров, перезапуска, валидации URL/SSL, расходов, создания товара | `client`, `pg_engine`, `config.py` | ★★★★★ |
| `backend/tests/test_gameplay_systems.py` | 4 интеграционных теста игровых механик | Воспроизводимость `seed`, автоматизация (`EXECUTED`/`FAILED`), адаптация и сброс, прогрессия и мультимагазины | `client`, `pg_engine`, `SimulationService` | ★★★★★ |

---

## 3. Полная карта Frontend (`frontend/`)

### 3.1 Точка входа, корень, макет и общие модули

| Файл | Назначение | Ключевые экспорты | Связан с | Данные (вход → выход) | Важность |
|---|---|---|---|---|---|
| `frontend/index.html` | HTML-оболочка с `<div id="root">` и подключением `/src/main.tsx` | DOM-контейнер `#root` | `src/main.tsx` | Загружает бандл Vite | ★★★★ |
| `frontend/vite.config.ts` | Конфигурация Vite + React + Tailwind v4 + прокси `/api` → `127.0.0.1:8000` | `defineConfig(...)` | `package.json`, backend `:8000` | Проксирует API-запросы без CORS-проблем в dev | ★★★★ |
| `frontend/src/main.tsx` | Настоящая точка входа React (`createRoot`), проверка `#root` | Монтирует `<StrictMode><App /></StrictMode>` | `App.tsx`, `index.css`, `App.css` | DOM `#root` → дерево React | ★★★★★ |
| `frontend/src/App.tsx` | Корневой компонент с глобальными провайдерами | `default function App`, `queryClient` | `ToastProvider.tsx`, `AppLayout.tsx` | Оборачивает приложение в TanStack Query + Toasts | ★★★★★ |
| `frontend/src/components/layout/AppLayout.tsx` | Навигационный каркас: desktop sidebar, mobile drawer, переключатель магазина, хост 10 страниц | `AppLayout`, `NAV_ITEMS` | Все 10 `pages/*.tsx`, `useShopData.ts`, `utils/format.ts` | `page`, `selectedStoreId` → рендер активной страницы | ★★★★★ |
| `frontend/src/components/common/ToastProvider.tsx` | Глобальный контекст уведомлений (успех/ошибка/инфо с автоскрытием 4.8с) | `ToastProvider`, `useToast` | `App.tsx`, все мутирующие страницы | `notify(kind, title, description)` → всплывающие тосты | ★★★★ |
| `frontend/src/components/ui/ui.tsx` | Библиотека переиспользуемых UI-примитивов | `Card`, `KpiCard`, `Badge`, `Modal`, `ConfirmDialog`, `PaginationBar` | Все 10 `pages/*.tsx` | Props → унифицированный тёмный UI | ★★★ |
| `frontend/src/components/store/StoreWorldCanvas.tsx` | Интерактивный изометрический SVG-мир магазина (эволюционирует Lvl 1 → 2 → 3) | `StoreWorldCanvas`, `SHELF_ZONES` | `DashboardPage.tsx`, `StoreWorldPage.tsx`, `types/api.ts`, `utils/format.ts` | `store`, `inventory`, `currentDay` → живые полки, склад, анимированные покупатели, инспектор полок | ★★★★★ |
| `frontend/src/hooks/useShopData.ts` | Кастомные TanStack Query хуки для чтения и мутаций с общей инвалидацией кэша | `useInvalidateAll`, `useStores`, `useSuppliers`, `useProgression`, `useNetworkAnalytics`, `useFinanceSummary`, `useDailyFinance`, `useReconciliation`, `useGameDays`, `useRunSimulation`, `useCreatePurchase`, `useCreateSale`, `useCreateWithdrawal`, `useCreateExpense`, `useUpgradeStage`, `useCreateStore` | `services/api.ts`, все страницы и `AppLayout.tsx` | Кэшированный серверный state + мутации | ★★★★★ |
| `frontend/src/services/api.ts` | Типизированный REST-клиент над `fetch` с парсингом ошибок backend | `api` (25 методов), `ApiClientError`, `request`, `buildQuery` | `types/api.ts`, `hooks/useShopData.ts`, `pages/*.tsx` | Параметры TS → HTTP JSON к `/api/v1/*` | ★★★★★ |
| `frontend/src/types/api.ts` | Все TypeScript-интерфейсы, зеркалящие Pydantic-схемы backend | 23 интерфейса (`Store`, `Product`, `InventoryItem`, `Operation`, `FinanceSummary`, `FinanceReconciliation`, `ProgressionStatus` и др.) | `services/api.ts`, все компоненты и страницы | Проверка контрактов на этапе компиляции | ★★★★ |
| `frontend/src/utils/format.ts` | Чистые функции форматирования денег, дат, типов операций и иконок | `formatMoney`, `formatSignedMoney`, `formatDateTime`, `formatOperationType`, `formatStoreType`, `getProductEmoji` | `AppLayout`, `StoreWorldCanvas`, все страницы | Строки `Decimal`/ISO → человекочитаемый UI | ★★★ |

### 3.2 Страницы приложения (`frontend/src/pages/`)

| Файл | Экран | Основные API / хуки | Ключевой функционал | Важность |
|---|---|---|---|---|
| `DashboardPage.tsx` | Главный командный центр | `useStores`, `useFinanceSummary`, `useDailyFinance`, `useProgression`, `useRunSimulation`, `api.getInventory`, `api.getOperations` | 4 KPI, быстрая симуляция (+1/+3/+5 дней + seed), мини-Store World, прогресс роста, график Recharts BarChart, последние события | ★★★★★ |
| `StoreWorldPage.tsx` | Интерактивный мир магазина | `useStores`, `useProgression`, `useGameDays`, `useFinanceSummary`, `useRunSimulation`, `api.runAutomationCheck` | Переключение филиалов, крупный `StoreWorldCanvas`, быстрые кнопки дня/автоматизации, лог последних дней | ★★★★ |
| `InventoryPage.tsx` | Склад и каталог товаров | `api.getInventory`, `api.createProduct`, `useStores`, `useSuppliers` | Поиск, фильтр по категории и статусу остатка, сортировка, пагинация, модальное окно добавления товара | ★★★★ |
| `PurchasesPage.tsx` | Оптовый рынок поставщиков | `useStores`, `useSuppliers`, `api.getInventory`, `useCreatePurchase` | Вкладки поставщиков, карточки с шагами `-5/-1/+1/+10`, липкая корзина с проверкой бюджета, диалог подтверждения | ★★★★★ |
| `SalesPage.tsx` | Касса (POS) и генератор дней | `useStores`, `api.getInventory`, `useCreateSale`, `useRunSimulation` | Ручная корзина покупателя с предупреждением о нехватке остатка + пакетный запуск симуляции с `seed` | ★★★★★ |
| `FinancePage.tsx` | Финансы и аудит сверки | `useFinanceSummary`, `useDailyFinance`, `useReconciliation`, `useCreateWithdrawal`, `useCreateExpense` | P&L (метод начисления), Cash Flow, график AreaChart, модалки вывода владельца и расхода, 6-пунктовый аудит сверки | ★★★★★ |
| `OperationsPage.tsx` | Журнал операций | `api.getOperations` | Поиск, фильтры по типу и источнику (`manual`/`simulation`/`automation`/`system`), сортировка, пагинация, модалка детального осмотра (`stock_before → stock_after`, `balance_before → balance_after`) | ★★★★★ |
| `AutomationPage.tsx` | Автозаказ | `api.getAutomationRules`, `api.createAutomationRule`, `api.updateAutomationRule`, `api.deleteAutomationRule`, `api.runAutomationCheck`, `api.getAutomationLogs` | CRUD правил, включение/пауза, ручной запуск проверки, журнал `EXECUTED`/`FAILED` с причинами | ★★★★★ |
| `DemandPage.tsx` | Адаптация спроса | `api.getDemandProfiles`, `api.getDemandLogs`, `api.adaptDemand`, `api.resetDemand` | Выбор `alpha` и окна `lookback`, честное описание формулы, график Baseline vs Adapted, неразрушающий сброс с подтверждением | ★★★★★ |
| `ProgressionPage.tsx` | Рост бизнеса и сеть | `useProgression`, `useNetworkAnalytics`, `useUpgradeStage`, `useCreateStore` | 3 карточки этапов с прогресс-барами всех условий, кнопка апгрейда, модалка открытия филиала, таблица аналитики сети | ★★★★ |
