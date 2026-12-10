# 01. История проекта, авторство и карта ответственности (`01_PROJECT_STORY.md`)

> **Важный принцип для собеседования:** Никогда не выдумывай факты, которые не подтверждаются Git-историей или которые рассыплются на втором уточняющем вопросе Senior-разработчика. Сильная позиция современного инженера в 2026 году — это **честное владение архитектурой и кодом** при прозрачном использовании AI-инструментов как ускорителя.

---

## Часть A. Реальная история создания (подтверждено Git и артефактами)

История репозитория `shop-tycoon` полностью прозрачна и состоит из **11 логических коммитов** в ветке `master`:

| # | Коммит | Этап | Что реально было сделано |
|---|---|---|---|
| 1 | `a8adf3c` | Инициализация и проектирование | Анализ `тестовое_задание.txt`, `details.txt`, прототипов `visual_example/`. Создание `PROJECT_PLAN.md`, `DEVELOPMENT_CHECKLIST.md`, `docs/ARCHITECTURE.md`, `docs/DATABASE_DESIGN.md`, `.gitignore`. |
| 2 | `d626496` | Ядро Backend и БД | Созданы 13 ORM-моделей SQLAlchemy 2.x, первая миграция Alembic (`dda50e8fac30`), Pydantic-схемы, все 8 сервисов (`Finance`, `Purchase`, `Sales`, `Catalog`, `Simulation`, `Automation`, `Demand`, `Progression`) и REST API `/api/v1/*`. |
| 3 | `423a041` | Автотесты Backend | Создан набор Pytest (12 тестов) на изолированной тестовой БД: коммерция, атомарность, сверка, симуляция с `seed`, автоматизация, адаптация, мультимагазины. Попутно откалиброваны пороги Stage 3 (`$1200` выручка / `$320` прибыль), так как первый прогон выявил завышенные пороги для 10-дневного цикла. |
| 4 | `e357765` | Frontend и демо-скрипт | Собран React 18 + TypeScript + Vite + Tailwind + TanStack Query + Recharts интерфейс (10 экранов на английском B1–B2 + изометрический SVG `StoreWorldCanvas`) и скрипт `scripts/demo.py`. |
| 5 | `7a0014a` | Визуальный QA и полировка | После рендера реальных скриншотов выявлены и исправлены 2 реальных UI-бага: (1) CSS `@keyframes` перебивал SVG `transform="translate(...)"` у покупателей; (2) мобильный заголовок `DashboardPage` требовал переноса (`flex-wrap`). |
| 6 | `95e4f11` | Скриншоты | Сохранены 9 скриншотов (desktop + mobile) в `screenshots/`. |
| 7 | `4bf496c` | Документация v1 | Созданы `README.md`, `docs/DEVELOPMENT_GUIDE.md`, `docs/AI_DEVELOPMENT_LOG.md`. |
| 8 | `3773fdb` | Гигиена Git | Добавлен `*.tsbuildinfo` в `.gitignore`. |
| 9 | `a975815` | Рефакторинг Frontend | Переход к классической структуре Vite + React + TS (`src/main.tsx`, `src/App.tsx`, `components/layout/AppLayout.tsx`, `components/ui/`, `components/common/`, `components/store/`, `utils/format.ts`, разделённые `tsconfig.app.json`/`tsconfig.node.json`). |
| 10 | `acc336e` | Миграция Backend на PostgreSQL 16 + Docker + Neon | Переход на `psycopg 3`, `docker-compose.yml` с volume `shop_tycoon_pgdata`, запрет скрытого fallback на SQLite, автонормализация Neon SSL и `DATABASE_URL_UNPOOLED` для Alembic, удаление `create_all()`. |
| 11 | `aa3f61a` + `79ee912` | Перенос данных и тесты на PostgreSQL | Написан `backend/scripts/migrate_sqlite_to_postgres.py`, перенесены все 337 записей из SQLite в PostgreSQL 16 с 100% сверкой (`$1600.30 == $1600.30`), Pytest переведён на PostgreSQL `shop_tycoon_test` (13/13 passed), обновлена вся документация. |

---

## Часть B. Инженерное разделение ответственности (модель «70% инженерного владения / 30% AI-ускорения»)

> **Важно понимать разницу между «кто напечатал символы» и «кто несёт инженерную ответственность».**
> В реальной коммерческой разработке с AI (Cursor, Antigravity, Copilot) распределение работы оценивается не по проценту сгенерированных строк, а по **инженерному вкладу в решения, архитектуру, требования, проверку и качество продукта**.

### Как честно и грамотно объяснить распределение 70% (разработчик) / 30% (AI-агент)

#### Твоя зона ответственности (70% инженерного веса проекта)
Это всё, без чего проект не был бы инженерным продуктом, и то, что ты обязан уверенно защищать как автор решений:
1. **Постановка задачи и продуктовые требования:** анализ ТЗ (`тестовое_задание.txt`), выбор языка интерфейса (B1–B2 English), отбор визуальных ориентиров (`visual_example/`), формулировка нефункциональных ограничений.
2. **Архитектурные решения и выбор стека:**
   - Выбор связки FastAPI + SQLAlchemy 2.x + PostgreSQL 16 + React/TS + TanStack Query.
   - Принцип «вся бизнес-логика и бухгалтерия только на backend, frontend — тонкий клиент».
   - Рефакторинг frontend к классической структуре Vite (`src/main.tsx` → `src/App.tsx` → `AppLayout.tsx`) и отказ от SQLite в пользу Docker PostgreSQL + Neon.
3. **Финансовая модель и инварианты целостности:**
   - Разделение Cash Flow и Accrual P&L (`Gross Profit = Revenue - COGS`, закупка = перевод денег в актив, вывод владельца ≠ расход бизнеса).
   - Использование `Decimal` / `Numeric` вместо `float`, снимок `unit_cost_snapshot`, 6-пунктовая сверка.
4. **Атомарность и защита данных:**
   - Требование полного отката при нехватке остатка или денег, `UniqueConstraint(store_id, product_id)`, `CHECK`-ограничения.
   - Требование безопасной миграции данных SQLite → PostgreSQL с бэкапом, `--dry-run`, синхронизацией sequences и отчётом.
5. **Приёмка, QA, отладка и интеграция:**
   - Проверка работы на реальном Docker PostgreSQL (включая диагностику конфликта локального порта 5432 с системным PostgreSQL Windows!).
   - Проверка миграций Alembic, Pytest (13/13), персистентности Docker volume, визуальной корректности desktop/mobile.

#### Зона AI-ускорения Antigravity (30% — рутина и генерация по спецификации)
Почему здесь оправдано использовать AI-агента:
1. **Шаблонный код (boilerplate):** генерация однотипных Pydantic-схем, TypeScript-интерфейсов (`types/api.ts`), CRUD-таблиц с пагинацией и повторяющейся Tailwind-разметки для 10 страниц.
2. **Первичная вёрстка SVG-сцены (`StoreWorldCanvas.tsx`) и графиков Recharts:** ускорение создания координат изометрических полигонов и конфигураций графиков.
3. **Ускорение написания тестов и миграционных скриптов:** генерация заготовок тест-кейсов и шаблонного кода переноса таблиц по заданному алгоритму с последующей ручной проверкой.
4. **Черновики технической документации и Mermaid-диаграмм:** структурирование описаний по уже готовому коду.

> **Честная оговорка для твоей подготовки:** Фактически на этапе создания этого репозитория основную часть кода в файлах написал AI-агент Antigravity под твоим управлением и промптами. Поэтому на собеседовании **нельзя врать «я руками написал каждую строчку без AI»** — опытный интервьюер сразу увидит несоответствие. Вместо этого используй честную и сильную формулировку (готовые формулировки есть в `13_TRICKY_QUESTIONS.md` и `15_AI_DEVELOPMENT_HISTORY.md`):
> *«Я использовал Antigravity как AI-напарника для ускорения кодогенерации и вёрстки, но сам управлял архитектурой, бизнес-требованиями, финансовой моделью, миграцией на PostgreSQL, ревьюил код, находил баги и полностью понимаю, как работает каждый модуль».*

---

## Часть C. Карта твоей технической ответственности (что нужно освоить до идеала)

Чтобы действительно **владеть** этим проектом на уровне Junior+ / Middle, ты должен уметь открыть любой из этих модулей и выполнить 3 задачи: **объяснить**, **найти баг**, **изменить поведение**:

### Приоритет 1 — Ядро бизнеса (освоить на 100%)
1. `backend/app/services/finance_service.py` — формулы баланса, COGS, P&L, вывода владельца и 6 проверок сверки.
2. `backend/app/services/purchase_service.py` и `sales_service.py` — транзакции `begin_nested()`, проверка остатков/баланса, средневзвешенная себестоимость.
3. `backend/app/models/entities.py` — 13 таблиц, связи FK, `UniqueConstraint`, `CheckConstraint`, `Numeric`.

### Приоритет 2 — Игровые алгоритмы и инфраструктура (освоить на 90%)
4. `backend/app/services/simulation_service.py` — `random.Random(seed)`, делегирование в `SalesService`, лимиты.
5. `backend/app/services/automation_service.py` — делегирование в `PurchaseService`, защита от дублей `processed_pairs`, логирование `FAILED`.
6. `backend/app/services/demand_service.py` — формула $D_{\text{new}} = \alpha A + (1 - \alpha) D_{\text{old}}$, границы `[min_demand, max_demand]`, неразрушающий сброс.
7. `backend/app/core/config.py` + `database/session.py` + `docker-compose.yml` + `migrate_sqlite_to_postgres.py` — PostgreSQL 16, `psycopg 3`, Neon pooled/unpooled, sequences.

### Приоритет 3 — Frontend и интеграция (освоить на 85%)
8. `frontend/src/main.tsx` → `App.tsx` → `components/layout/AppLayout.tsx`.
9. `frontend/src/services/api.ts` + `hooks/useShopData.ts` — `fetch`, `ApiClientError`, TanStack Query и `invalidateQueries()`.
10. Ключевые экраны: `DashboardPage.tsx`, `PurchasesPage.tsx`, `SalesPage.tsx`, `FinancePage.tsx`, `StoreWorldCanvas.tsx`.
