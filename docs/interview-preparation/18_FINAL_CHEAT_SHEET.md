# 18. Финальная шпаргалка перед собеседованием (`18_FINAL_CHEAT_SHEET.md`)

> Пробеги глазами за **10 минут до интервью** — здесь все ключевые цифры, формулы, пути и сильные ответы на одной странице.

---

## 1. Паспорт проекта в цифрах
- **Стек Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x, `psycopg 3`, Alembic, PostgreSQL 16 (Docker + Neon), Pytest.
- **Стек Frontend:** Vite 6, React 18, TypeScript 5 (`strict: true`), Tailwind CSS v4, TanStack Query v5, Recharts, Lucide React.
- **Масштаб:** 13 таблиц PostgreSQL · ~35 REST-эндпоинтов `/api/v1/*` · 8 доменных сервисов · 10 экранов UI (B1–B2 English) + интерактивный SVG `StoreWorldCanvas` · 13 автотестов Pytest на PostgreSQL (`shop_tycoon_test`).
- **Миграция SQLite → PostgreSQL:** перенесены **337 / 337 строк** по 13 таблицам, сумма регистра **\$1600.30 == \$1600.30**, синхронизированы все sequences, проверены новые записи `Op #85`/`#86` и рестарт Docker volume (`down` → `up`).

---

## 2. Главные формулы (помнить без запинки)
- **Денежный баланс:** $\text{Cash} = \text{Initial Capital} + \text{Sales} - \text{Purchases} - \text{OpEx} - \text{Owner Withdrawals} = \sum \text{finance\_transactions.amount}$
- **Валовая прибыль:** $\text{Gross Profit} = \text{Revenue} - \text{COGS}$
- **Чистая прибыль:** $\text{Net Profit} = \text{Gross Profit} - \text{Operating Expenses}$ *(закупка и вывод владельца НЕ уменьшают прибыль!)*
- **Средневзвешенная себестоимость:** $\text{new\_avg} = \frac{\text{old\_qty} \cdot \text{old\_avg} + \text{bought\_qty} \cdot \text{buy\_price}}{\text{old\_qty} + \text{bought\_qty}}$ (`Numeric(12, 4)`)
- **Балансовое уравнение (Проверка #6 сверки):** $\text{Cash} + \text{Inventory Value} = \text{Initial Capital} + \text{Net Profit} - \text{Owner Withdrawals}$
- **Адаптация спроса (экспоненциальное сглаживание, НЕ AI):** $D_{\text{new}} = \alpha \cdot A + (1 - \alpha) \cdot D_{\text{old}}$, $\alpha = 0.30$, границы `[0.50, 40.00]`.

---

## 3. Куда смотреть в коде (топ-10 файлов)
1. `frontend/src/main.tsx` → `src/App.tsx` → `components/layout/AppLayout.tsx` — вход, провайдеры, макет.
2. `frontend/src/services/api.ts` & `hooks/useShopData.ts` — REST-клиент (`ApiClientError`) и TanStack Query (`qc.invalidateQueries()`).
3. `frontend/src/components/store/StoreWorldCanvas.tsx` — эволюционирующий изометрический SVG-магазин.
4. `backend/app/main.py` — `lifespan`, `verify_database_connection`, `verify_schema_migrated` (без `create_all()`!).
5. `backend/app/core/config.py` & `database/session.py` — валидация PostgreSQL/Neon (`sslmode=require`, `DATABASE_URL_UNPOOLED`, запрет SQLite, `pool_pre_ping=True`, `get_db`).
6. `backend/app/models/entities.py` — 13 ORM-таблиц с `UNIQUE`, `CHECK`, `FK`, `Numeric`.
7. `backend/app/services/finance_service.py` — бухгалтерия и 6-пунктовый `reconcile()`.
8. `backend/app/services/purchase_service.py` & `sales_service.py` — атомарные транзакции (`begin_nested()`), `unit_cost_snapshot`.
9. `backend/app/services/simulation_service.py`, `automation_service.py`, `demand_service.py` — `random.Random(seed)`, делегирование в `SalesService`/`PurchaseService`, сглаживание.
10. `backend/scripts/migrate_sqlite_to_postgres.py` & `docker-compose.yml` — безопасный перенос данных + `setval` + Docker volume `shop_tycoon_pgdata`.

---

## 4. Топ-6 коротких убийственных ответов
1. **Почему `def`, а не `async def` в FastAPI?** Синхронный SQLAlchemy + `psycopg 3`: `def` идёт в threadpool и не блокирует event loop.
2. **Почему 2 URL для Neon?** `-pooler` (`DATABASE_URL`) для HTTP-запросов, прямой (`DATABASE_URL_UNPOOLED`) для DDL-миграций Alembic.
3. **Как защитились от частичной продажи?** Сначала суммирование `requested_by_product` и проверка всех остатков до записи → потом `with db.begin_nested():` + `CHECK (quantity >= 0)` в PostgreSQL.
4. **Почему не `float`?** Двоичное округление ломает бухгалтерию; используем `Decimal` + `Numeric(12, 2)` / `Numeric(12, 4)`.
5. **Что сломалось при миграции и как чинили?** Синхронизировали PostgreSQL sequences через `setval(pg_get_serial_sequence(...))` и развели конфликт порта 5432 на Windows через `${POSTGRES_PORT:-5432}`.
6. **Как использовали AI?** Честно: архитектура, инварианты, рефакторинг на PostgreSQL и проверка (13 тестов + сверка + скриншоты) под моим контролем; AI ускорил рутинный код и вёрстку, а я полностью понимаю и могу доработать любой файл.
