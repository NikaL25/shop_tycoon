# 04. Глубокий разбор Backend: Python и FastAPI (`04_BACKEND_DEEP_DIVE.md`)

---

## 1. Жизненный цикл FastAPI-приложения (`backend/app/main.py`)

### Уровень 1 — Простыми словами
Когда ты запускаешь `uvicorn app.main:app`, сервер сначала проверяет: «А работает ли PostgreSQL? А созданы ли таблицы через Alembic?». Если всё в порядке и магазинов в базе ещё нет — создаёт стартовый ларёк. После этого открывает двери и начинает принимать HTTP-запросы от React.

### Уровень 2 — Технический разбор `main.py`
```python
@asynccontextmanager
async def lifespan(_app: FastAPI):
    verify_database_connection()
    verify_schema_migrated()
    logger.info("Connected to PostgreSQL target: %s", settings.safe_database_target)

    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield
```
- **Почему `lifespan` вместо устаревшего `@app.on_event("startup")`?** В современном FastAPI `lifespan` — рекомендованный асинхронный контекстный менеджер (код до `yield` выполняется при старте, после `yield` — при остановке).
- **Почему нет `Base.metadata.create_all()`?** В PostgreSQL-проекте схемой управляет строго **Alembic**. `verify_schema_migrated()` через `sqlalchemy.inspect(engine)` проверяет наличие таблиц `stores`, `products`, `operations`, `finance_transactions` и, если миграции забыли прогнать, сразу выдаёт чёткую инструкцию `cd backend && alembic upgrade head`.
- **Middleware и роутеры:**
  - `CORSMiddleware` разрешает запросы с `settings.cors_origin_list` (`http://localhost:5173`, `http://127.0.0.1:5173` и др.).
  - `register_exception_handlers(app)` подключает 5 глобальных обработчиков ошибок.
  - Подключаются 3 роутера под общим префиксом `/api/v1`: `catalog_router`, `operations_finance_router`, `gameplay_router`.

---

## 2. Конфигурация и безопасность (`backend/app/core/config.py`)

Класс `Settings(BaseSettings)` из `pydantic-settings` автоматически читает `backend/.env` и переменные окружения ОС:
- `database_url: str` — обязательное поле, проходит через `@field_validator("database_url")` → `normalize_postgres_url(...)`.
- `database_url_unpooled: str | None` — опциональный прямой URL для Neon Alembic-миграций.
- `test_database_url: str | None` — отдельная тестовая БД (`shop_tycoon_test`).
- **Что делает `normalize_postgres_url()`:**
  1. Отклоняет пустую строку и `sqlite://` с понятным `ValueError` (никакого скрытого переключения на SQLite!).
  2. Преобразует `postgres://` и `postgresql://` (формат, который копируется из консоли Neon) в `postgresql+psycopg://` (драйвер psycopg 3).
  3. Проверяет наличие hostname и имени БД через `urllib.parse.urlparse`.
  4. Если хост заканчивается на `.neon.tech`, автоматически добавляет `sslmode=require`.
- **`mask_database_url()`:** заменяет пароль на `***` перед выводом в логи.

---

## 3. Dependency Injection и SQLAlchemy Session (`backend/app/database/session.py`)

```python
def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a PostgreSQL database session per HTTP request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```
**Как это работает в FastAPI:**
1. При каждом HTTP-запросе FastAPI видит параметр `db: Session = Depends(get_db)`.
2. Запускает генератор до `yield db` и передаёт открытую сессию в функцию эндпоинта.
3. После того как эндпоинт вернул ответ (или бросил исключение!), FastAPI гарантированно выполняет блок `finally: db.close()`, возвращая соединение в пул `Engine`.
4. **Бонус для тестов:** в `backend/tests/conftest.py` мы делаем `app.dependency_overrides[get_db] = override_get_db`, подменяя боевую БД на тестовую `shop_tycoon_test` без изменения ни одной строчки рабочего кода!

---

## 4. Почему эндпоинты синхронные (`def`), а не `async def`?

> **Частый хитрый вопрос на собеседовании по FastAPI!**

В `api/catalog.py`, `api/operations_finance.py`, `api/gameplay.py` все маршруты объявлены как обычные `def` (например, `def create_purchase(...)`), тогда как обработчики исключений и `lifespan` — `async def`.

**Почему это ПРАВИЛЬНО в FastAPI?**
- Наш SQLAlchemy `Engine` и `psycopg 3` используются в **синхронном** режиме.
- Если в FastAPI объявить маршрут как `async def`, но внутри делать синхронный SQL-запрос к PostgreSQL, это **заблокирует главный asyncio event loop** для всех остальных клиентов!
- Когда маршрут объявлен как обычный `def`, FastAPI/Starlette автоматически запускает его в пуле рабочих потоков (**threadpool via AnyIO**), поэтому event loop остаётся свободным, а параллельные запросы обслуживаются корректно.
- Переход на `async def` имеет смысл только вместе с `create_async_engine` и `AsyncSession`.

---

## 5. Централизованная обработка ошибок (`backend/app/core/exceptions.py`)

Иерархия доменных исключений:
- `AppError` (базовый класс, HTTP `400`, поля `code`, `message`, `details`)
  - `NotFoundError` (HTTP `404`, `NOT_FOUND`)
  - `InsufficientFundsError` (HTTP `400`, `INSUFFICIENT_FUNDS`, детали `available_balance`, `required_amount`)
  - `InsufficientStockError` (HTTP `400`, `INSUFFICIENT_STOCK`, детали `product_name`, `available_quantity`, `requested_quantity`)
  - `BusinessRuleError` (HTTP `409`, `BUSINESS_RULE_VIOLATION`)

Пять глобальных `@app.exception_handler(...)` перехватывают:
1. `AppError` → возвращает точный код и понятное сообщение.
2. `RequestValidationError` (ошибки Pydantic) → HTTP `422` со списком `{field, message}`.
3. `IntegrityError` (нарушение `UNIQUE`/`FK`/`CHECK` в PostgreSQL) → HTTP `409 DATA_CONFLICT` без раскрытия имён таблиц и ограничений!
4. `SQLAlchemyError` → HTTP `500 DATABASE_ERROR` без утечки SQL.
5. `Exception` → HTTP `500 INTERNAL_ERROR` без стек-трейса.

---

## 6. Pydantic v2 валидация (`backend/app/schemas/`)

- `Field(..., gt=0, le=10000)` — автоматическая валидация диапазонов до входа в бизнес-логику.
- `@model_validator(mode="after")` в `ProductCreate` проверяет связь двух полей: `base_selling_price > base_purchase_price`.
- `model_config = ConfigDict(from_attributes=True)` позволяет Pydantic напрямую считывать атрибуты из ORM-объектов SQLAlchemy (`SupplierResponse.model_validate(row)`).
- `Generic[T]` в `PaginatedResponse(BaseModel, Generic[T])` позволяет писать `response_model=PaginatedResponse[OperationResponse]` — Swagger автоматически генерирует точную схему для каждой таблицы!
- **Сериализация `Decimal`:** Pydantic v2 сериализует `Decimal("1595.10")` в JSON как строку `"1595.10"`, чтобы браузерный `JSON.parse` не превратил деньги в неточный JS `Number` раньше времени.

---

## 7. Разбор всех ключевых Python-конструкций на реальном коде проекта

| Конструкция | Где используется в Shop Tycoon | Зачем нужна в этом месте |
|---|---|---|
| `async def` / `yield` | `main.py` (`lifespan`), `exceptions.py` (handlers) | Требуется ASGI-интерфейсом FastAPI/Starlette для startup/shutdown и перехвата исключений |
| `@asynccontextmanager` | `main.py` (`@asynccontextmanager async def lifespan`) | Превращает генератор с `yield` в асинхронный контекстный менеджер (`async with`) |
| `@classmethod` vs `@staticmethod` | Все сервисы (`FinanceService`, `PurchaseService`, `SalesService`) | `@classmethod` (`cls`) нужен, когда метод вызывает другие методы этого же класса (например `FinanceService.get_summary` вызывает `cls.get_cogs` и `cls.get_inventory_value`); `@staticmethod` — для независимых методов без `self`/`cls` |
| `@field_validator`, `@model_validator` | `config.py`, `schemas/product.py` | Декларативная валидация Pydantic v2 на этапе создания объекта |
| `@property` | `config.py` (`migration_database_url`, `safe_database_target`, `cors_origin_list`) | Вычисляемые поля, к которым обращаются как к обычным атрибутам без скобок |
| `with` (Context Manager) | `with db.begin_nested():` (`sales_service.py`, `purchase_service.py`), `with pg_engine.begin() as conn:` (`migrate_sqlite_to_postgres.py`) | Автоматический `SAVEPOINT`/`COMMIT` при успехе и `ROLLBACK` при любой ошибке |
| `try / except / finally` | `session.py` (`finally: db.close()`), `automation_service.py` (ловит `InsufficientFundsError` и пишет `FAILED` в лог) | Гарантированное освобождение ресурсов и контролируемая обработка бизнес-отказов |
| `Decimal` + `ROUND_HALF_UP` | `core/decimal_utils.py` и все финансовые сервисы | Точная бухгалтерская арифметика без артефактов двоичного `float` |
| `defaultdict(int)` | `sales_service.py` (`requested_by_product`), `simulation_service.py` (`sold_by_product`, `missed_by_product`) | Удобное суммирование количеств по ключу без ручной проверки `if key not in d:` |
| List / Dict / Generator comprehensions | `finance_service.py`: `sum((Decimal(r.quantity) * Decimal(r.avg_unit_cost) for r in rows), Decimal("0.0000"))`; `catalog_service.py`: `[cls._to_response(p) for p in rows]` | Чистая, быстрая трансформация коллекций и агрегация `Decimal` |
| Type hints (`int \| None`, `list[Store]`, `Mapped[Decimal]`, `Generic[T]`) | Во всём `backend/app/` | Самодокументируемый код, автогенерация OpenAPI/Swagger, строгость SQLAlchemy 2.x |
| Декораторы маршрутов `@router.post(...)` | `api/catalog.py`, `api/operations_finance.py`, `api/gameplay.py` | Регистрация HTTP-метода, пути, `response_model` и `status_code` в FastAPI |
