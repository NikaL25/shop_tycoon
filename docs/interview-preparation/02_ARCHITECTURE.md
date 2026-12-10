# 02. Архитектура Shop Tycoon (`02_ARCHITECTURE.md`)

---

## Уровень 1 — Простыми словами (аналогия ресторана)

Представь современный ресторан:
- **Зал для гостей (`Frontend` — React + TypeScript):** красивое меню, витрина магазина, кнопки «Заказать» и «Продать». Гость никогда не ходит на кухню сам и не лезет в сейф — он лишь нажимает кнопку и получает готовый результат.
- **Официанты (`FastAPI Routers` + `Pydantic`):** принимают заказ у гостя, проверяют, что заказ написан разборчиво (не «минус 5 кофе»), передают его шеф-повару и возвращают красивое блюдо или вежливое объяснение, если чего-то нет.
- **Шеф-повар и главный бухгалтер (`Services`):** единственное место, где готовят и считают деньги. Официант не считает сдачу в уме, гость не считает прибыль в браузере — всё строго по рецептам в сервисах.
- **Сейф и амбарная книга (`PostgreSQL 16` + `SQLAlchemy` + `Alembic`):** надёжное хранилище, где физически невозможно записать отрицательный остаток на складе или потерять запись при отключении света.

---

## Уровень 2 — Техническая архитектура

### Общая схема системы

```mermaid
flowchart TB
    Browser["Browser (Desktop / Mobile)"] --> Main["frontend/src/main.tsx"]
    Main --> App["frontend/src/App.tsx (QueryClientProvider + ToastProvider)"]
    App --> Layout["components/layout/AppLayout.tsx"]
    Layout --> Pages["10 Pages (Dashboard, StoreWorld, Inventory, Purchases, Sales, Finance, Operations, Automation, Demand, Progression)"]
    Pages --> Hooks["hooks/useShopData.ts (TanStack Query v5)"]
    Hooks --> ApiClient["services/api.ts (fetch + ApiClientError)"]

    ApiClient -->|"HTTP JSON /api/v1/* (Vite proxy in dev)"| FastAPI["backend/app/main.py"]
    FastAPI --> Routers["api/catalog.py | api/operations_finance.py | api/gameplay.py"]
    Routers --> Pydantic["schemas/*.py (Pydantic v2 Validation)"]
    Routers --> DI["Depends(get_db) -> SQLAlchemy Session"]
    Routers --> Services["services/*.py (8 Domain Services)"]
    FastAPI -.-> Exc["core/exceptions.py (Centralized JSON Error Handlers)"]

    Services --> ORM["models/entities.py (13 SQLAlchemy 2.x Models)"]
    ORM --> Engine["database/session.py (psycopg 3, pool_pre_ping=True)"]
    Engine -->|"Local Docker (localhost:5432/5433) or Neon Pooled (-pooler + SSL)"| PG[("PostgreSQL 16")]
    Alembic["Alembic Migrations (DATABASE_URL_UNPOOLED)"] --> PG
```

### Слои Backend и их границы ответственности

| Слой | Папка | Что имеет право делать | Что ЗАПРЕЩЕНО делать |
|---|---|---|---|
| **Transport (HTTP)** | `app/api/` | Принимать HTTP-запросы, валидировать параметры через Pydantic, внедрять `Session` через `Depends(get_db)`, вызывать методы сервисов, возвращать HTTP-статусы | Писать бизнес-логику, считать деньги, напрямую вызывать `db.commit()` |
| **Validation (DTO)** | `app/schemas/` | Описывать входные/выходные контракты JSON, проверять диапазоны (`gt=0`, `min_length`), маржу (`sell > buy`) | Обращаться к базе данных |
| **Domain Logic** | `app/services/` | Реализовывать все бизнес-правила, транзакции (`begin_nested`, `commit`, `rollback`), `Decimal`-формулы, переиспользовать другие сервисы | Знать про HTTP-статусы FastAPI (бросают только доменные `AppError`) |
| **Persistence (ORM)** | `app/models/` | Описывать таблицы, типы (`Numeric`, `TIMESTAMPTZ`), связи `relationship`, `CheckConstraint`, `UniqueConstraint`, `Index` | Содержать бизнес-процессы |
| **Infrastructure** | `app/core/`, `app/database/` | Конфигурация `.env`, валидация URL PostgreSQL/Neon, создание `Engine`, `SessionLocal`, централизованные обработчики исключений | Знать про конкретные UI-сценарии |

### Слои Frontend и их границы ответственности

| Слой | Папка | Ответственность |
|---|---|---|
| **Bootstrap** | `src/main.tsx`, `src/App.tsx` | Монтирование в `#root`, подключение глобальных провайдеров (`QueryClientProvider`, `ToastProvider`) |
| **Layout** | `src/components/layout/AppLayout.tsx` | Навигация (sidebar + mobile drawer), выбор активного магазина (`selectedStoreId`), переключение экранов с синхронизацией URL `?page=...` |
| **Pages** | `src/pages/*.tsx` | Композиция экранов, локальный UI-state (фильтры, корзина, открытые модалки) |
| **Domain & UI Components** | `src/components/store/`, `ui/`, `common/` | Визуальный мир `StoreWorldCanvas`, универсальные карточки/модалки/пагинация, тосты |
| **Server State** | `src/hooks/useShopData.ts` | Кэширование ответов API через TanStack Query и автоматическая инвалидация после мутаций |
| **HTTP Client & Contracts** | `src/services/api.ts`, `src/types/api.ts` | Единая точка `fetch`, обработка `ApiClientError`, TypeScript-типы |
| **Pure Helpers** | `src/utils/format.ts` | Чистое форматирование валюты, дат и иконок (без бизнес-вычислений!) |

---

## Ключевые архитектурные решения (и почему именно они)

### 1. Вся бизнес-логика строго на Backend
- **Почему:** Если считать остатки, COGS или прибыль в React, данные разойдутся между браузером и БД, а любой пользователь сможет подменить цену в DevTools.
- **Как реализовано:** Frontend лишь отправляет `{ store_id, items: [{ product_id, quantity }] }`, а цены, итог, себестоимость, изменение баланса и проверку остатков делает backend в `PurchaseService` / `SalesService`.

### 2. Переиспользование сервисов вместо дублирования (Single Source of Truth)
- `SimulationService` **никогда** не создаёт продажи напрямую через `db.add(Operation(...))` — он вызывает `SalesService.execute_sale(...)`.
- `AutomationService` **никогда** не реализует свою закупку — он вызывает `PurchaseService.execute_purchase(...)`.
- `StoreService`, `PurchaseService`, `SalesService`, `ProgressionService` берут денежный баланс **только** через `FinanceService.get_cash_balance(...)`.
- **Плюс:** Если изменится правило расчёта себестоимости или валидации баланса, оно автоматически заработает и в ручном режиме, и в симуляции, и в автоматизации.

### 3. Почему нет слоя Repository?
- **Альтернатива:** Отдельные классы `StoreRepository`, `ProductRepository` с методами `get_by_id`, `list_all`.
- **Почему не добавляли:** В SQLAlchemy 2.x сам `Session` уже реализует паттерны Unit of Work и Identity Map. Для проекта масштаба 13 таблиц дополнительный слой абстракции только раздул бы код без реальной пользы (over-engineering). При росте проекта сервисы легко перевести на репозитории.

### 4. Почему TanStack Query вместо Redux?
- **Суть:** 95% состояния в Shop Tycoon — это **серверное состояние** (остатки, финансы, операции, правила в PostgreSQL), а локального состояния минимум (корзина, фильтры, активная вкладка).
- **Почему TanStack Query лучше:** Автоматический кэш, дедупликация запросов, удобные флаги `isPending`/`isLoading` и мгновенное обновление всего интерфейса через `qc.invalidateQueries()` после любой мутации. Redux потребовал бы в 4 раза больше шаблонного кода.

### 5. Две строки подключения PostgreSQL (`DATABASE_URL` + `DATABASE_URL_UNPOOLED`)
- **Почему:** Облачный Neon для обычного трафика рекомендует **pooled**-хост (`-pooler`, через PgBouncer), а для миграций Alembic — **прямой (unpooled)** хост, потому что PgBouncer в transaction mode конфликтует с DDL-сессиями и prepared statements.
- **Как реализовано:** `Settings.migration_database_url` в `backend/app/core/config.py` автоматически берёт `DATABASE_URL_UNPOOLED`, если он задан, иначе `DATABASE_URL`. Для локального Docker обе переменные указывают на один контейнер.

### 6. Почему нет `Base.metadata.create_all()` в `main.py`?
- **Проблема `create_all()`:** Не умеет изменять существующие таблицы, не хранит историю изменений схемы и может скрыть рассинхронизацию моделей и БД.
- **Наше решение:** Схема управляется **только через Alembic** (`alembic upgrade head`), а при старте `main.py` вызывает `verify_schema_migrated()` и выдаёт понятную ошибку, если миграции не применены.
