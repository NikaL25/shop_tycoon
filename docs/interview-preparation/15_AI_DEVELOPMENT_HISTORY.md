# 15. История работы с AI (Antigravity) и как уверенно о ней говорить (`15_AI_DEVELOPMENT_HISTORY.md`)

---

## 1. Фактическая хронология сессии с Antigravity

Вся разработка проекта зафиксирована в локальном логе Antigravity (`C:\Users\User\.gemini\antigravity\brain\083648de-fce4-4057-bbc3-3b9e63e51c1a\.system_generated\logs\transcript.jsonl`) и в [docs/AI_DEVELOPMENT_LOG.md](file:///c:/Users/User/Desktop/shop-tycoon/docs/AI_DEVELOPMENT_LOG.md).

### Этап A — Создание MVP (SQLite + FastAPI + React)
1. Анализ `тестовое_задание.txt`, `details.txt` и 3 визуальных референсов `visual_example/`.
2. Проектирование 13 таблиц и написание планов (`PROJECT_PLAN.md`, `ARCHITECTURE.md`, `DATABASE_DESIGN.md`).
3. Реализация backend (модели, Alembic `dda50e8fac30`, 8 сервисов, 35 эндпоинтов) и 12 автотестов Pytest.
4. Реализация React + TS + Tailwind + Recharts UI (10 страниц + `StoreWorldCanvas`) и демо-скрипта `scripts/demo.py`.
5. Живая проверка: обнаружение и исправление бага позиционирования SVG-покупателей и мобильного заголовка, съёмка 9 скриншотов.

### Этап B — Инженерный рефакторинг (Vite Classic + PostgreSQL 16 + Docker + Neon)
6. Полный аудит репозитория и SQLite-базы (337 строк, 13 таблиц), создание резервной копии `backend/backups/shop_tycoon_sqlite_backup.db` и плана `docs/REFACTORING_PLAN.md`.
7. Рефакторинг frontend в классическую структуру Vite (`src/main.tsx`, `src/App.tsx`, `components/layout/AppLayout.tsx`, `components/{common,ui,store}`, `utils/format.ts`, `tsconfig.app.json`/`tsconfig.node.json`).
8. Перевод backend на PostgreSQL 16 + `psycopg 3`, создание `docker-compose.yml` + `backend/Dockerfile`, настройка Neon (`DATABASE_URL` / `DATABASE_URL_UNPOOLED` / SSL), удаление `create_all()`, диагностика конфликта порта `5432` на Windows.
9. Написание и прогон `backend/scripts/migrate_sqlite_to_postgres.py` (`--dry-run`, live-перенос 337/337 строк, идемпотентный ре-ран, `DATABASE_MIGRATION_REPORT.md`).
10. Перевод Pytest на PostgreSQL (`shop_tycoon_test`, 13/13 passed), проверка записи `Op #85`/`#86` после синхронизации sequences и проверка персистентности Docker volume через `docker compose down`/`up`.

---

## 2. Как интервьюер оценивает использование AI (и как не провалиться)

| Ошибочная стратегия (провал) | Сильная стратегия (оффер) |
|---|---|
| «Я вообще не пользовался AI, всё написал руками» → провал на первом же детальном вопросе про конкретную строчку | «Я использовал Antigravity как AI-ускоритель, сам задавал архитектуру, финансовые инварианты, проверял каждый этап тестами и полностью понимаю код» |
| «Это AI сгенерировал, я не знаю, как оно работает» → немедленный отказ | «Эту часть я генерировал с помощью AI по моему ТЗ, но я ревьюил код и могу подробно объяснить, как работает `begin_nested()`, `avg_unit_cost` и `setval()`» |
| Не знать реальных багов и ограничений проекта | Спокойно назвать 4 реально пойманных бага и 5 конкретных улучшений для продакшена |

---

## 3. Практический чек-лист «Как превратить AI-assisted код в 100% свой»

Чтобы на собеседовании говорить уверенно и спокойно, проделай руками 4 коротких упражнения на своей локальной машине (займёт 1–2 часа):
1. **Открой `backend/app/services/sales_service.py`** и проследи глазами строки с `requested_by_product`, `InsufficientStockError`, `begin_nested()` и `unit_cost_snapshot`. Попробуй временно сломать `requested_by_product` и запусти `pytest -v` — посмотри, как упадёт тест атомарности, затем верни обратно!
2. **Открой `backend/app/services/finance_service.py`** и вручную на калькуляторе пересчитай 6 проверок `reconcile()` на цифрах из `http://127.0.0.1:5173/?page=finance`.
3. **Открой `backend/scripts/migrate_sqlite_to_postgres.py`** и запусти `python scripts/migrate_sqlite_to_postgres.py --dry-run` — посмотри реальный вывод в терминале.
4. **Сделай небольшое изменение своими руками** (например, добавь новую категорию товара или поменяй `LOW_STOCK_THRESHOLD` в `catalog_service.py` с `8` на `10`) и проверь, как обновится UI! После этого ты на 100% будешь чувствовать себя хозяином кодовой базы.
