# 11. Самые сложные технические моменты проекта (`11_HARDEST_TECHNICAL_PARTS.md`)

> Ниже — **7 реальных инженерных сложностей**, которые действительно решались в Shop Tycoon (ни одной выдуманной проблемы), а в конце — 3 готовых ответа на главный вопрос собеседования **«Что было самым сложным в разработке?»** (на 20 секунд, 1 минуту и 3 минуты).

---

## 1. Бухгалтерская согласованность: Cash Flow ≠ Net Profit + точная 6-пунктовая сверка

- **Суть задачи:** Разделить денежный поток и прибыль методом начисления так, чтобы после сотен закупок, продаж, расходов, выводов владельца и смены цен в каталоге балансовое уравнение `Cash + Inventory == Initial Capital + Net Profit - Owner Withdrawals` сходилось до цента (`$0.00`).
- **Почему сложно:** Новички списывают закупку товара сразу в «расходы» и используют `float`, из-за чего прибыль уходит в минус при пополнении склада, смена цены товара ломает прошлую отчётность, а округление даёт дрейф в центы.
- **Модули и функции:** `core/decimal_utils.py`, `services/finance_service.py` (`get_summary`, `get_cogs`, `reconcile`), `purchase_service.py`, `sales_service.py`.
- **Реализация:** `Decimal` + `Numeric(12, 2)` / `Numeric(12, 4)` (4 знака для `avg_unit_cost`), неизменяемый `unit_cost_snapshot` на `OperationItem`, баланс только как `SUM(finance_transactions.amount)`, выводы владельца в отдельной категории.
- **Альтернативы:** FIFO-партии (`inventory_lots`) — точнее для скоропортящихся товаров, но сложнее в поддержке; кэшированная колонка `stores.cash_balance` — быстрее на чтение, но рискует рассинхронизироваться с леджером.
- **Проверка:** `FinanceService.reconcile()` + `test_purchase_and_sale_update_stock_balance_and_reconcile` (где цена товара намеренно меняется после продажи).

---

## 2. Атомарность многотоварных продаж и защита от частичного списания

- **Суть задачи:** При продаже корзины из N товаров нельзя допустить, чтобы 1-й товар списался со склада, а на 2-м операция упала с «нет в наличии».
- **Почему сложно:** В корзине может быть один и тот же `product_id` в двух строках, или ошибка БД может произойти уже после частичных `UPDATE inventories`.
- **Модули и функции:** `services/sales_service.py` (`SalesService.execute_sale`), `models/entities.py` (`CheckConstraint("quantity >= 0")`).
- **Реализация:** Двухфазный алгоритм: сначала агрегация `requested_by_product` и проверка всех остатков ДО любой записи; затем все записи внутри `with db.begin_nested():` (SQL `SAVEPOINT`) с `db.rollback()` при исключении + страховка на уровне PostgreSQL `CHECK (quantity >= 0)`.
- **Альтернативы:** Оптимистичные блокировки (`version` column) или пессимистичные (`SELECT ... FOR UPDATE`) для высоконагруженного многопоточного продакшена.
- **Проверка:** `test_sale_atomicity_prevents_partial_execution`.

---

## 3. Безопасный перенос данных из SQLite в PostgreSQL 16 без потери связей и с синхронизацией sequences

- **Суть задачи:** Перенести 337 живых записей по 13 таблицам с сохранением точных `id`, внешних ключей, `Decimal`, `NULL`, `BOOLEAN` и UTC-дат.
- **Почему сложно:**
  1. Нарушение порядка вставки ломает `FOREIGN KEY` в PostgreSQL.
  2. SQLite хранит `BOOLEAN` как `0/1`, даты как строки, а `NUMERIC` может отдать как `float`.
  3. После вставки явных `id` (1..84) PostgreSQL `SERIAL` sequences остаются на `1`, и первая новая запись после миграции падает с `UniqueViolation`!
- **Модули и функции:** `backend/scripts/migrate_sqlite_to_postgres.py` (`read_sqlite_data`, `convert_row`, `sync_postgres_sequences`, `write_report`).
- **Реализация:** Открытие SQLite строго `mode=ro`, топологический порядок `MIGRATION_TABLE_ORDER`, явная конвертация `Decimal(str(val))`, единая транзакция PostgreSQL, синхронизация всех sequence через `setval(pg_get_serial_sequence(...), MAX(id), true)`, идемпотентность и автоматический отчёт `docs/DATABASE_MIGRATION_REPORT.md`.
- **Проверка:** `--dry-run`, live-перенос (`337/337`, `$1600.30 == $1600.30`), повторный идемпотентный запуск, реальная вставка `Op #85` и `Op #86`.

---

## 4. Двойная совместимость БД: Docker PostgreSQL 16 + Neon Cloud PostgreSQL (Pooled vs Direct)

- **Суть задачи:** Сделать так, чтобы один и тот же backend без изменения бизнес-логики работал с локальным Docker PostgreSQL и с облачным Neon.
- **Почему сложно:** Neon требует `sslmode=require`, усыпляет простаивающий compute (scale-to-zero рвёт старые соединения в пуле), а PgBouncer (`-pooler`) ломает DDL-миграции Alembic. К тому же на локальной Windows-машине порт `5432` может быть занят системным PostgreSQL (мы реально поймали это при запуске!).
- **Модули и функции:** `core/config.py` (`normalize_postgres_url`, `migration_database_url`), `database/session.py` (`pool_pre_ping=True`, `pool_recycle=300`), `alembic/env.py`, `docker-compose.yml`.
- **Реализация:** Две переменные `DATABASE_URL` и `DATABASE_URL_UNPOOLED`, автодобавление `sslmode=require` для `.neon.tech`, `pool_pre_ping=True`, настраиваемый `${POSTGRES_PORT:-5432}` в Docker Compose и постоянный volume `shop_tycoon_pgdata`.

---

## 5. Воспроизводимая симуляция без обхода бизнес-логики

- **Суть задачи:** Генерировать десятки операций за несколько дней с повторяемым `seed`, не дублируя логику продаж и не уводя кассу в минус дневной арендой.
- **Модули и функции:** `services/simulation_service.py` (`SimulationService.run_days`).
- **Реализация:** Локальный `rng = random.Random(seed_used)`, делегирование каждой покупки в `SalesService.execute_sale(..., commit=False)`, списание аренды через `min(avail_cash, daily_cost)`, бюджет `max_operations_per_simulation = 2000`.
- **Проверка:** `test_simulation_is_reproducible_with_same_seed`.

---

## 6. Автоматизация с защитой от дублей и честным логированием отказов

- **Суть задачи:** Автозаказ должен работать через обычный `PurchaseService`, не заказывать товар дважды за один проход и не падать при нехватке денег.
- **Модули и функции:** `services/automation_service.py` (`AutomationService.run_check`).
- **Реализация:** `UniqueConstraint(store_id, product_id)` в БД + множество `processed_pairs` в проходе + `try/except InsufficientFundsError` с записью `AutomationLog(status="FAILED", message=exc.message)`.

---

## 7. Живой изометрический SVG-мир (`StoreWorldCanvas.tsx`) и мобильная адаптивность

- **Суть задачи:** Сделать не скучную таблицу, а визуальный эволюционирующий магазин, отражающий реальные остатки из PostgreSQL.
- **Реальный пойманный баг:** CSS `@keyframes` с `transform: translate(...)` перебивал SVG-атрибут `transform="translate(300, 290)"`, из-за чего покупатель отображался в левом верхнем углу `(0, 0)`. Починили вложенными `<g>`: внешний задаёт позицию на полу, внутренний — анимацию ходьбы.

---

## Готовые ответы на вопрос «Что было самым сложным в разработке?»

### Вариант 1 — Короткий (20 секунд)
> «Самым сложным было обеспечить строгую финансовую целостность при переходе на PostgreSQL: отделить денежный поток от чистой прибыли на `Decimal`, гарантировать атомарность многотоварных продаж и перенести все существующие данные из SQLite в PostgreSQL 16 с сохранением связей и синхронизацией последовательностей `SERIAL` так, чтобы 6-пунктовая бухгалтерская сверка сходилась до цента».

### Вариант 2 — Средний (1 минута)
> «Я бы выделил две самые сложные технические задачи. Первая — финансовая модель и атомарность. В розничном магазине покупка товара на склад уменьшает кассу, но не уменьшает прибыль — себестоимость списывается только при продаже через снимок средневзвешенной цены `unit_cost_snapshot`, а выводы владельца вообще отделены от P&L. Чтобы доказать корректность расчётов, мы сделали всё на `Decimal`/`Numeric` и написали 6-пунктовую функцию сверки, проверяющую балансовое уравнение `Cash + Inventory == Initial Capital + Net Profit - Withdrawals`.
> Вторая задача — перенос проекта с SQLite на PostgreSQL 16 с поддержкой Docker и Neon. Нужно было убрать `create_all()`, настроить Alembic на прямой `DATABASE_URL_UNPOOLED`, написать идемпотентный скрипт миграции в строгом порядке внешних ключей и синхронизировать PostgreSQL sequences через `setval`, чтобы новые операции не конфликтовали по `id`. После переноса все 337 записей и сумма регистра \$1600.30 сошлись один в один».

### Вариант 3 — Подробный технический (3 минуты)
> *(Используй структуру из 4 блоков: 1) Бухгалтерский инвариант и `Numeric(12, 4)` для `avg_unit_cost` + `unit_cost_snapshot` против изменения истории; 2) Двухфазная валидация + `with db.begin_nested()` + PostgreSQL `CHECK (quantity >= 0)` в `SalesService.execute_sale` и переиспользование сервисов в `SimulationService` и `AutomationService`; 3) Реальный кейс миграции на PostgreSQL 16 — `psycopg 3`, `pool_pre_ping=True` для Neon scale-to-zero, разделение pooled/unpooled URL, конфликт системного порта 5432 на Windows, скрипт `migrate_sqlite_to_postgres.py` с `--dry-run`, `setval(pg_get_serial_sequence(...))` и проверкой `docker compose down`/`up` на Docker volume; 4) Проверка через 13 автотестов Pytest прямо на `shop_tycoon_test`.)*
