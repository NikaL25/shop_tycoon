# 14. Готовые презентации проекта Shop Tycoon (`14_PROJECT_PRESENTATION.md`)

> Выбери сценарий под формат собеседования. Все цифры, файлы и технологии здесь на 100% соответствуют реальному репозиторию.

---

## Сценарий 1 — Лифтовая презентация (30 секунд)

> «Я разработал full-stack веб-приложение **Shop Tycoon** — симулятор управления розничным бизнесом от одного уличного ларька до торговой сети.
> Backend написан на **Python, FastAPI, SQLAlchemy 2.x, Alembic и PostgreSQL 16** (в Docker локально и с готовой интеграцией облачного Neon), frontend — на **React, TypeScript, Vite, Tailwind и TanStack Query**.
> Ключевой упор я сделал на инженерное качество: строгий финансовый учёт на `Decimal` с разделением кассы и прибыли, 6-пунктовую автоматическую сверку, атомарные закупки и продажи, воспроизводимую симуляцию по `seed`, автозаказ и статистическую адаптацию спроса. Всё покрыто 13 автотестами Pytest на PostgreSQL».

---

## Сценарий 2 — Стандартный рассказ на техническом собеседовании (2 минуты)

> «**Shop Tycoon** создавался как полнофункциональное full-stack задание на позицию Junior+ / Middle, чтобы показать не просто CRUD с таблицами, а реальную бизнес-логику, целостность данных и удобный игровой интерфейс.
>
> **Продукт и фичи:** Игрок начинает с одного ларька (`Sunrise Corner Stall`) и стартового капитала \$1500. Он закупает товары у поставщиков, продаёт их на кассе, запускает воспроизводимую симуляцию нескольких игровых дней по `seed`, настраивает правила автозаказа при низком остатке, адаптирует прогноз спроса на основе реальных продаж, выводит прибыль владельцу и постепенно вырастает до Магазина и Торговой сети с несколькими независимыми филиалами. Чтобы интерфейс ощущался как игра, я сделал интерактивный изометрический SVG-магазин (`StoreWorldCanvas`), полки которого в реальном времени отражают остатки из PostgreSQL.
>
> **Стек и архитектура:**
> - **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x, `psycopg 3`, Alembic, PostgreSQL 16 в Docker (с постоянным volume `shop_tycoon_pgdata`) и поддержкой Neon (`DATABASE_URL` + `DATABASE_URL_UNPOOLED` + SSL).
> - **Frontend:** классическая структура Vite + React 18 + TypeScript + Tailwind v4 + TanStack Query + Recharts. Вся бизнес-логика и бухгалтерия живут строго на backend; frontend работает только через REST API `/api/v1/*`.
>
> **Самые важные технические решения:**
> - **Финансы:** все деньги считаются через `Decimal` и `NUMERIC`. Закупка переводит деньги в актив `Inventory Value`, себестоимость (`COGS`) списывается при продаже через снимок средневзвешенной цены `unit_cost_snapshot`, а вывод владельца отделён от чистой прибыли. Встроенная 6-пунктовая сверка проверяет уравнение `Cash + Inventory == Initial Capital + Net Profit - Withdrawals` с точностью до цента.
> - **Атомарность и миграция:** многотоварные продажи выполняются внутри `begin_nested()` с полной отменой при нехватке любого товара. В ходе рефакторинга я перевёл проект с SQLite на PostgreSQL 16 и написал идемпотентный скрипт миграции, который перенёс все 337 записей с синхронизацией sequences и точной сверкой регистра (\$1600.30).
> - **Качество и AI:** я использовал Antigravity для ускорения рутины и вёрстки, но сам управлял архитектурой, финансовыми инвариантами и приёмкой; бизнес-логика подтверждена 13 тестами Pytest прямо на PostgreSQL».

---

## Сценарий 3 — Подробная защита перед Senior / Tech Lead (5 минут)

### 1. Контекст и задача (40 сек)
- Расскажи про задачу «От ларька до торговой сети» и цель сделать инженерно чистый продукт с живым игровым UI (английский B1–B2) и честной бухгалтерией.

### 2. Архитектура и стек (1 мин)
- **Слои Backend:** `api/` (3 роутера, ~35 эндпоинтов, `def` для threadpool с синхронным SQLAlchemy) → `schemas/` (Pydantic v2, `@model_validator`) → `services/` (8 доменных сервисов без циклических зависимостей) → `models/entities.py` (13 таблиц) → `database/session.py` (`psycopg 3`, `pool_pre_ping=True`) → PostgreSQL 16.
- **Слои Frontend:** классический Vite (`index.html` → `src/main.tsx` → `src/App.tsx` с `QueryClientProvider` и `ToastProvider` → `components/layout/AppLayout.tsx` → 10 страниц). Серверное состояние — через TanStack Query (`useShopData.ts` + `qc.invalidateQueries()`).

### 3. База данных, Docker, Neon и перенос из SQLite (1 мин 10 сек)
- 13 нормализованных таблиц с `FOREIGN KEY` (`RESTRICT` на истории операций, `CASCADE` на складе/правилах), `UNIQUE(store_id, product_id)` и `CHECK(quantity >= 0)`.
- `Base.metadata.create_all()` удалён — схемой управляет только Alembic (`alembic check` → чисто).
- Docker Compose (`postgres:16-alpine`, volume `shop_tycoon_pgdata`, healthcheck `pg_isready`), готовность к Neon (`DATABASE_URL` pooled + `DATABASE_URL_UNPOOLED` direct + авто-`sslmode=require`).
- Расскажи живой кейс переноса 337 строк скриптом `migrate_sqlite_to_postgres.py`: read-only SQLite, топологический порядок таблиц, конвертация `Decimal`/`bool`/UTC, `setval(pg_get_serial_sequence(...))`, отчёт `DATABASE_MIGRATION_REPORT.md` и проверка `docker compose down`/`up`.

### 4. Ключевые бизнес-модули (1 мин 20 сек)
- **Финансы (`FinanceService`):** разделение Cash Flow и P&L, `Numeric(12, 4)` для `avg_unit_cost`, неизменяемый `unit_cost_snapshot`, отдельный `owner_withdrawal`, 6-пунктовая сверка.
- **Атомарность (`PurchaseService`, `SalesService`):** агрегация `requested_by_product` до записи + `with db.begin_nested():`.
- **Симуляция (`SimulationService`):** `random.Random(seed)`, все продажи через `SalesService`, аренда `min(avail_cash, daily_cost)`, бюджет 2000 операций.
- **Автоматизация (`AutomationService`):** через `PurchaseService`, `processed_pairs`, логи `EXECUTED`/`FAILED`.
- **Адаптация спроса (`DemandAdaptationService`):** честное экспоненциальное сглаживание $D_{\text{new}} = \alpha A + (1-\alpha) D_{\text{old}}$, clamping `[0.50, 40.00]`, неразрушающий сброс.

### 5. Сложности, AI и дальнейшее развитие (50 сек)
- Назови 2–3 реальных пойманных бага (баланс Stage 3, SVG CSS `transform`, порт 5432 на Windows).
- Честно расскажи про работу с Antigravity (архитектура/инварианты/QA под твоим контролем, ускорение рутины через AI, проверка 13 тестами Pytest на PostgreSQL).
- Заверши 3 конкретными улучшениями: JWT-аутентификация, `SELECT ... FOR UPDATE` для конкурентных продаж, Vitest/Playwright на frontend.
