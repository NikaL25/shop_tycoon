# 19. План изучения проекта перед собеседованием (`19_LEARNING_ROADMAP.md`)

---

## Вариант A — Ускоренная подготовка за 1 день (4–5 часов)

| Блок | Время | Что изучить | Практическая проверка |
|---|---|---|---|
| **1. Картина целиком** | 40 мин | `00_PROJECT_MAP.md`, `01_PROJECT_STORY.md`, `02_ARCHITECTURE.md` | Нарисуй по памяти на листке схему слоёв от браузера до PostgreSQL |
| **2. Бухгалтерия и транзакции** | 60 мин | `08_FINANCIAL_LOGIC.md` + открой `finance_service.py`, `purchase_service.py`, `sales_service.py` | Объясни вслух, почему закупка ≠ убыток, и назови 6 проверок `reconcile()` |
| **3. PostgreSQL, Docker, Neon, Миграция** | 50 мин | `05_DATABASE_DEEP_DIVE.md`, `DATABASE_MIGRATION_REPORT.md` + `config.py`, `session.py`, `docker-compose.yml` | Объясни разницу `DATABASE_URL` vs `DATABASE_URL_UNPOOLED`, `setval()` и Docker volume |
| **4. Алгоритмы и Frontend** | 50 мин | `09_AUTOMATION_AND_ADAPTATION.md`, `03_FRONTEND_DEEP_DIVE.md`, `06_API_AND_DATA_FLOW.md` | Проведи вслух цепочку клика «Confirm & Receive Delivery» до PostgreSQL |
| **5. Защита и неудобные вопросы** | 60 мин | `11_HARDEST_TECHNICAL_PARTS.md`, `13_TRICKY_QUESTIONS.md`, `14_PROJECT_PRESENTATION.md`, `18_FINAL_CHEAT_SHEET.md` | Проговори 2-минутную презентацию вслух 2 раза и запусти интерактивную защиту! |

---

## Вариант B — Глубокое освоение за 5 дней (по 1.5–2 часа в день)

- **День 1 (Фундамент и БД):** `00`, `01`, `02`, `05` + изучи `entities.py`, `dda50e8fac30_initial_schema.py`, `docker-compose.yml`, запусти `docker compose ps` и `alembic current`.
- **День 2 (Ядро Backend и Финансы):** `04`, `08`, `10` + пройди глазами `main.py`, `config.py`, `exceptions.py`, `finance_service.py`, `purchase_service.py`, `sales_service.py`. Запусти `pytest -v`.
- **День 3 (Игровые системы и Миграция):** `07`, `09`, `11` + разбери `simulation_service.py`, `automation_service.py`, `demand_service.py`, `progression_service.py`, `migrate_sqlite_to_postgres.py`.
- **День 4 (Frontend и Потоки данных):** `03`, `06` + открой `main.tsx`, `App.tsx`, `AppLayout.tsx`, `api.ts`, `useShopData.ts`, `StoreWorldCanvas.tsx`, `PurchasesPage.tsx`, `FinancePage.tsx`. Сделай мелкую правку руками (например, текст или порог low stock) и собери `npm run build`.
- **День 5 (Симуляция собеседования):** `12` (пробеги 120 вопросов), `13`, `14`, `15`, `16`, `17`, `18` → пройди **интерактивную защиту** со мной!

---

## Как запустить интерактивную защиту проекта

Когда будешь готов проверить свои знания в боевых условиях, просто напиши в этот чат фразу:

> **«Начинаем защиту Shop Tycoon»**

После этого я перейду в режим **строгого технического интервьюера (Senior / Tech Lead)**:
1. Буду задавать **строго по одному вопросу за раз** (от общих → архитектура → frontend → backend → PostgreSQL/SQLAlchemy → финансы и алгоритмы → сложные кейсы → вопросы про AI).
2. Не буду подсказывать ответ до твоей попытки.
3. После каждого твоего ответа дам:
   - оценку по шкале **1–10**,
   - разбор ошибок и неточностей,
   - эталонный ответ уровня Junior+ / Middle,
   - конкретный пример и путь к файлу в твоём проекте,
   - дожимающий уточняющий вопрос!
