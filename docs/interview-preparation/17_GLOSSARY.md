# 17. Глоссарий терминов проекта (`17_GLOSSARY.md`)

> Каждое понятие объяснено в двух форматах: **простыми словами** (для быстрого понимания) и **технически** (как сказать на собеседовании) + где оно в Shop Tycoon.

---

### Бухгалтерия и бизнес-логика
- **Cash Flow (Денежный поток)** — *Просто:* сколько живых денег вошло и вышло из кассы. *Технически:* сумма знаковых записей `finance_transactions.amount` (`FinanceService.get_cash_balance`).
- **Accrual P&L (Прибыль методом начисления)** — *Просто:* заработок от реальных продаж за вычетом себестоимости проданного и операционных расходов. *Технически:* `Net Profit = Revenue - COGS - Operating Expenses` (`FinanceService.get_summary`).
- **COGS (Cost of Goods Sold — Себестоимость продаж)** — *Просто:* за сколько магазин сам купил именно те товары, которые уже продал покупателям. *Технически:* `SUM(operation_items.quantity * operation_items.unit_cost_snapshot)` по продажам.
- **Weighted Average Cost (Средневзвешенная себестоимость)** — *Просто:* средняя закупочная цена всех оставшихся на полке штук товара. *Технически:* `inventories.avg_unit_cost` (`Numeric(12, 4)`), обновляется в `PurchaseService`.
- **Owner Withdrawal (Вывод владельца)** — *Просто:* деньги, которые хозяин забрал из кассы себе. *Технически:* `transaction_type='owner_withdrawal'`; уменьшает кассу, **не** уменьшает `Net Profit`.
- **Reconciliation (Финансовая сверка)** — *Просто:* автоматическая ревизия, проверяющая, что ни один цент и ни одна единица товара не пропали. *Технически:* 6 проверок в `FinanceService.reconcile()`, включая `Cash + Inventory == Initial Capital + Net Profit - Withdrawals`.
- **Exponential Smoothing (Экспоненциальное сглаживание)** — *Просто:* плавное обновление прогноза в сторону реальных продаж. *Технически:* $D_{\text{new}} = \alpha A + (1 - \alpha) D_{\text{old}}$ (`DemandAdaptationService`, не AI).
- **Seed (Зерно генератора)** — *Просто:* стартовое число, задающее повторяемую последовательность «случайных» событий. *Технически:* `random.Random(seed_used)` в `SimulationService`.

### База данных, PostgreSQL, SQLAlchemy, Docker, Neon
- **ACID** — 4 свойства надёжной транзакции БД: Atomicity (атомарность), Consistency (согласованность), Isolation (изолированность), Durability (сохранность).
- **SAVEPOINT (`db.begin_nested()`)** — вложенная точка отката внутри транзакции PostgreSQL; используется в `PurchaseService` и `SalesService`.
- **ORM (Object-Relational Mapping)** — отображение таблиц PostgreSQL на Python-классы (`backend/app/models/entities.py`, SQLAlchemy 2.x).
- **Engine vs Session** — `Engine` хранит пул TCP-соединений к PostgreSQL (`database/session.py`), а `Session` — рабочая транзакция одного HTTP-запроса (`get_db`).
- **`flush()` vs `commit()`** — `flush()` отправляет SQL в открытую транзакцию и получает `id` (можно откатить); `commit()` навсегда фиксирует транзакцию на диске.
- **Проблема N+1 и `joinedload`** — лишние SQL-запросы в цикле по связям; решается жадной загрузкой `joinedload(...)` (`OperationService`).
- **Alembic** — инструмент версионируемых миграций схемы БД (`alembic upgrade head`, `alembic check`).
- **PostgreSQL Sequence (`SERIAL`)** — внутренний счётчик автоинкремента `id`; после переноса данных с явными `id` синхронизируется через `setval(pg_get_serial_sequence(...), MAX(id), true)`.
- **Docker Volume (`shop_tycoon_pgdata`)** — постоянное хранилище данных вне жизненного цикла контейнера; переживает `docker compose down`, удаляется только при `down -v`.
- **Neon (Pooled vs Direct / Unpooled)** — облачный serverless PostgreSQL: `-pooler` (PgBouncer) используется приложением (`DATABASE_URL`), прямой хост без `-pooler` — миграциями Alembic (`DATABASE_URL_UNPOOLED`).
- **`pool_pre_ping=True`** — проверка живости соединения перед выдачей из пула; защищает от обрывов при рестарте контейнера и Neon scale-to-zero.
- **Idempotency (Идемпотентность)** — свойство операции давать одинаковый результат без дублей при повторном запуске (`seed_initial_data`, `migrate_sqlite_to_postgres.py`).

### Backend и Frontend
- **Dependency Injection (`Depends(get_db)`)** — передача зависимостей фреймворком FastAPI; позволяет чисто закрывать сессию и подменять БД в тестах.
- **Pydantic v2** — библиотека валидации и сериализации JSON-схем (`backend/app/schemas/`).
- **CORS** — механизм браузера, контролирующий кросс-доменные запросы (`CORSMiddleware` в `main.py`).
- **Server State vs Client State** — данные из БД (кэшируются TanStack Query в `useShopData.ts`) против локальных UI-контролов (`useState` корзины/фильтров).
- **Query Invalidation (`qc.invalidateQueries()`)** — пометка кэша TanStack Query устаревшим после мутации для синхронного обновления UI с сервера.
- **Type Narrowing / Generics** — сужение типов (`err instanceof ApiClientError`, `x is NonNullable<...>`) и обобщённые типы (`PaginatedResponse<T>`, `request<T>`).
