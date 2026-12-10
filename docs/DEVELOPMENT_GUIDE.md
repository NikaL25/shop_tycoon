# Руководство разработчика (Development Guide) — Shop Tycoon

Этот документ написан с позиции **Middle Full-stack разработчика** и рассчитан одновременно на **технического специалиста / интервьюера** и на **человека без глубокого технического бэкграунда**.

Для каждого важного понятия приведены:
1. **Простыми словами** — как это работает на бытовой аналогии.
2. **Техническая суть** — как это реализовано в коде.
3. **Реальный фрагмент кода** — напрямую из этого репозитория.
4. **Альтернативы и обоснование выбора** — почему выбрано именно это решение.

---

## 1. Анализ требований

**Простыми словами:** Прежде чем строить магазин, мы составляем смету и правила бухгалтерии: как считаются деньги, что делать, если товар закончился, и как магазин будет расти.

**Техническая суть:** Из `тестовое_задание.txt` и `details.txt` выделены 5 критических инвариантов системы:
1. Денежный баланс не может быть просто числом, которое «подкручивают вручную» — он обязан выводиться из неизменяемой истории финансовых транзакций.
2. Закупка товара — это перевод денег в складской актив, а не мгновенный убыток; себестоимость списывается только в момент продажи.
3. Нельзя продать больше товара, чем есть на складе, и нельзя потратить больше денег, чем есть в кассе (атомарность).
4. Адаптация спроса должна менять только *будущие* расчёты, не переписывая прошлые операции.
5. Интерфейс веб-приложения должен быть живым игровым симулятором на понятном английском языке (уровень B1–B2), а не просто скучной таблицей.

---

## 2. Выбор технологий

| Слой | Технология | Почему выбрано | Альтернативы |
|---|---|---|---|
| **Backend** | Python 3.12+ + FastAPI | Строгая типизация, встроенный Swagger/OpenAPI, чистый Dependency Injection, высокая скорость разработки. | Django (тяжелее для чистого REST API), Flask (нет встроенной валидации и автодокументации). |
| **ORM & Миграции** | SQLAlchemy 2.x + Alembic | Стандарт индустрии в Python; строгая типизация `Mapped[...]`, прозрачные транзакции и версионируемые миграции. | Сырой `sqlite3` (много ручного SQL и риска ошибок), Tortoise ORM (менее зрелые миграции). |
| **БД** | SQLite | Нулевая стоимость и мгновенный запуск без Docker и серверов БД; при этом архитектура не привязана к SQLite-хакам. | PostgreSQL (идеален для продакшена с высокой нагрузкой, но усложняет локальную проверку задания). |
| **Frontend** | React 18 + TypeScript + Vite | Предсказуемый компонентный UI, проверка контрактов API на этапе компиляции, мгновенная сборка. | Vue/Svelte (отличные, но React + TS — стандарт рынка для Full-stack). |
| **Состояние сервера** | TanStack Query v5 | Автоматическое кэширование, инвалидация данных после мутаций и управление состояниями загрузки/ошибок. | Redux Toolkit (избыточен, если основное состояние живёт на сервере), ручной `useEffect` (много boilerplate и багов с гонками запросов). |
| **Стили и Графики** | Tailwind CSS v4 + Recharts + Lucide | Быстрая сборка адаптивного дизайна (desktop + mobile) и читаемые финансовые графики без тяжёлых UI-фреймворков. | Material UI / Ant Design (выглядят как обычные корпоративные админки, мешают игровому стилю). |

---

## 3. Архитектура и структура проекта

**Простыми словами:** Система устроена как хорошо организованный ресторан: зал для гостей (**Frontend**), официанты на приёме заказов (**FastAPI Routers**), шеф-повар с рецептами (**Services**) и кладовая с учётной книгой (**SQLAlchemy + SQLite**). Официант никогда не готовит еду сам, а гость не заходит на кухню пересчитывать кассу.

**Техническая суть:** Применена модульная многослойная архитектура:
- `backend/app/api/` — только HTTP-маршруты, парсинг query-параметров и вызов сервисов.
- `backend/app/schemas/` — Pydantic-контракты входа и выхода.
- `backend/app/services/` — вся бизнес-логика и финансовые формулы.
- `backend/app/models/` — ORM-модели с ограничениями целостности.
- `backend/app/database/` — подключение, сессии и начальное заполнение (`seed.py`).
- `backend/app/core/` — настройки, `Decimal`-утилиты и централизованная обработка ошибок.
- `frontend/src/` — `app/`, `pages/`, `components/`, `hooks/`, `services/`, `types/`.

**Обоснование:** Мы не стали вводить лишние слои вроде DDD-агрегатов или абстрактных фабрик репозиториев: для проекта уровня Junior+/Middle прямая работа сервисов с SQLAlchemy 2.x `Session` делает код прозрачным, читаемым и легко тестируемым.

---

## 4. Проектирование БД и ORM (SQLAlchemy 2.x)

**Простыми словами:** База данных — это строго разлинованные журналы учёта. В журнале склада физически нельзя записать число меньше нуля или дважды завести один и тот же кофе для одного магазина.

**Техническая суть:** В `backend/app/models/entities.py` описаны 13 таблиц с внешними ключами, индексами, уникальными и `CHECK`-ограничениями. Даже если в коде когда-нибудь появится баг, сама база данных заблокирует отрицательный остаток или дубликат.

Реальный фрагмент из `backend/app/models/entities.py`:

```python
class Inventory(Base):
    """Current stock level and weighted average cost of one product in one store."""

    __tablename__ = "inventories"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_inventory_store_product"),
        CheckConstraint("quantity >= 0", name="ck_inventory_quantity_nonneg"),
        CheckConstraint("avg_unit_cost >= 0", name="ck_inventory_avg_cost_nonneg"),
        Index("ix_inventories_store_product", "store_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), nullable=False, default=Decimal("0.0000")
    )
```

Важная деталь SQLite: по умолчанию SQLite не проверяет `FOREIGN KEY`! В `backend/app/database/session.py` мы принудительно включаем проверку на каждом соединении:

```python
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """Enforce SQLite foreign key constraints on every connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
```

---

## 5. REST API, Pydantic и Dependency Injection

**Простыми словами:**
- **REST API** — это понятные адреса для действий (`GET /products` — посмотреть, `POST /purchases` — закупить, `PATCH /automation/rules/1` — изменить правило).
- **Pydantic** — строгий контролёр на входе, который не пропустит отрицательную цену или пустое имя товара.
- **Dependency Injection (DI)** — механизм, при котором FastAPI сам выдаёт каждому запросу свежую сессию базы данных и гарантированно закрывает её после ответа.

Реальный фрагмент Pydantic-схемы из `backend/app/schemas/product.py`:

```python
class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    base_purchase_price: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("10000.00"))
    base_selling_price: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("20000.00"))

    @model_validator(mode="after")
    def validate_margin(self) -> "ProductCreate":
        if self.base_selling_price <= self.base_purchase_price:
            raise ValueError("Selling price must be greater than purchase price.")
        return self
```

Реальный фрагмент DI-зависимости и маршрута из `backend/app/database/session.py` и `backend/app/api/operations_finance.py`:

```python
def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session per HTTP request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

```python
@router.post("/purchases", response_model=OperationResponse, status_code=status.HTTP_201_CREATED)
def create_purchase(payload: PurchaseCreate, db: Session = Depends(get_db)) -> OperationResponse:
    op = PurchaseService.execute_purchase(
        db,
        store_id=payload.store_id,
        supplier_id=payload.supplier_id,
        items=payload.items,
        description=payload.description,
        source="manual",
    )
    return OperationService.to_response(op)
```

**Альтернативы:** Глобальная переменная сессии БД (приводит к утечкам соединений и гонкам между запросами). Использование `Depends(get_db)` также позволяет в Pytest за 1 строку подменить боевую БД на тестовую через `app.dependency_overrides[get_db]`.

---

## 6. SQLAlchemy Sessions, Транзакции и Атомарность

**Простыми словами:** Транзакция — это правило «всё или ничего». Если покупатель положил в корзину 2 кофе и 1 упаковку яблок, а яблок на складе нет — продажа отменяется целиком. Кофе не спишется, а деньги не начислятся.

**Техническая суть:** В `SalesService.execute_sale` (`backend/app/services/sales_service.py`) сначала выполняется полная валидация всех позиций (включая суммирование повторяющихся товаров в одной корзине), а затем все записи (`Operation`, `Inventory`, `OperationItem`, `FinanceTransaction`) выполняются внутри `with db.begin_nested():` (SQL SAVEPOINT) с общим `db.commit()` или полным `db.rollback()` при исключении:

```python
        try:
            with db.begin_nested():
                op = Operation(
                    store_id=store.id,
                    game_day_id=game_day_id,
                    operation_type="sale",
                    source=source,
                    total_amount=total_revenue,
                    balance_before=balance_before,
                    balance_after=balance_after,
                    description=desc,
                )
                db.add(op)
                db.flush()
                # ... обновление остатков и создание OperationItem + FinanceTransaction ...
                db.flush()

            if commit:
                db.commit()
        except Exception:
            if commit:
                db.rollback()
            raise
```

**Зачем параметр `commit: bool = True`?** Когда `SalesService` вызывается из HTTP-запроса, он фиксирует транзакцию сразу (`commit=True`). Когда он вызывается внутри `SimulationService` 20 раз за один игровой день, используется `commit=False`, чтобы весь игровой день сохранялся целостно и быстро.

---

## 7. Почему `Decimal`, а не `float`

**Простыми словами:** Обычные дробные числа в компьютерах (`float`) хранятся в двоичной системе, из-за чего `0.1 + 0.2` превращается в `0.30000000000000004`. В бухгалтерии такая «потерянная копейка» ломает сверку. `Decimal` считает деньги точно так же, как человек на бумаге — в десятичной системе.

Реальный фрагмент из `backend/app/core/decimal_utils.py`:

```python
TWO_PLACES = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")

def to_money(value: Decimal | int | str) -> Decimal:
    """Convert a numeric value to a 2-decimal-place money Decimal using ROUND_HALF_UP."""
    if isinstance(value, float):
        value = str(value)
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
```

В базе данных деньги хранятся в `Numeric(12, 2)`, а средневзвешенная себестоимость единицы товара (`avg_unit_cost`) — в `Numeric(12, 4)` (4 знака после запятой), чтобы при многократных закупках по разным ценам не накапливалась погрешность округления.

---

## 8. CRUD и Сервисный слой (Финансовые расчёты и сверка)

**Простыми словами:**
- **CRUD** (Create, Read, Update, Delete) — базовые операции со справочниками (создать товар, отфильтровать склад, удалить правило).
- **Сервисы** — умные модули, где живут правила игры и бухгалтерии.

### Как работает финансовая модель в `FinanceService`
1. **Денежный баланс** всегда вычисляется как сумма всех знаковых записей таблицы `finance_transactions`:
   `Начальный капитал + Продажи − Закупки − Операционные расходы − Выводы владельца`.
2. **Прибыль (метод начисления)** отделена от денежного потока:
   - `Валовая прибыль = Выручка − Себестоимость проданных товаров (COGS)`
   - `Чистая прибыль = Валовая прибыль − Операционные расходы`
   - Покупка партии на склад уменьшает кассу, но увеличивает стоимость запасов (`Inventory Value`) — чистая прибыль при этом не падает.
   - Вывод денег владельцем уменьшает кассу, но не считается расходом бизнеса.
3. **Сверка финансов (`FinanceService.reconcile`)** проверяет 6 инвариантов, включая главное бухгалтерское тождество:
   `Касса + Стоимость склада == Начальный капитал + Чистая прибыль − Выводы владельца`.

Реальный фрагмент из `backend/app/services/finance_service.py`:

```python
        # Check 6: Balance Sheet Accounting Identity
        # Assets (Cash + Inventory) == Equity (Initial Capital + Net Profit - Owner Withdrawals)
        assets = to_money(summary.cash_balance + summary.inventory_value)
        equity = to_money(
            summary.initial_capital + summary.net_profit - summary.owner_withdrawals
        )
        diff6 = to_money(assets - equity)
        checks.append(
            ReconciliationCheckItem(
                check_name="Accounting Equation (Assets = Equity)",
                passed=(abs(diff6) <= Decimal("0.02")),
                expected=f"${equity} (Capital + Net Profit - Withdrawals)",
                actual=f"${assets} (Cash + Inventory Value)",
                difference=f"${diff6}",
                note="Verifies that cash flow, inventory value, profit, and owner withdrawals stay in exact balance.",
            )
        )
```

---

## 9. Генерация операций (Симуляция), Автоматизация и Адаптация спроса

### 9.1 Воспроизводимая симуляция (`SimulationService`)
**Простыми словами:** Чтобы протестировать, как магазин переживёт неделю торговли, мы «прокручиваем время». Если задать одинаковое начальное число (`seed`), каждый раз придут те же покупатели с теми же корзинами.

**Техническая суть:** Мы используем изолированный генератор `rng = random.Random(seed_used)` вместо глобального `random`, поэтому параллельные вызовы и тесты никогда не мешают друг другу. Каждая покупка симулированного клиента проходит строго через `SalesService.execute_sale(...)` — бизнес-логика никогда не обходится напрямую через ORM.

### 9.2 Автоматизация (`AutomationService`)
**Простыми словами:** Игрок задаёт правило: «Если кофе меньше 15 штук — закажи 30 штук». Система проверяет склад и сама оформляет заказ, а если денег не хватает — честно записывает причину отказа в журнал.

**Техническая суть:** `AutomationService.run_check` вызывает существующий `PurchaseService.execute_purchase(..., source="automation")`. Внутри одного прохода ведётся множество `processed_pairs: set[tuple[int, int]]` — защита от двойного срабатывания на одну пару `(store_id, product_id)`. При `InsufficientFundsError` ошибка перехватывается и фиксируется в `AutomationLog(status="FAILED", message=exc.message)`.

### 9.3 Адаптация спроса (`DemandAdaptationService`)
**Простыми словами:** Если покупатели стабильно разбирают товар хуже или лучше ожидаемого, магазин плавно корректирует прогноз спроса на будущее. При этом старые чеки и отчёты прошлых дней не меняются.

**Техническая суть:** Это **детерминированная статистическая формула экспоненциального сглаживания** (не нейросеть и не AI-модель):

$$D_{\text{new}} = \alpha \cdot A + (1 - \alpha) \cdot D_{\text{old}}$$

Реальный фрагмент из `backend/app/services/demand_service.py`:

```python
            total_sold = int(db.scalar(sold_stmt) or 0)
            actual_daily = to_demand(Decimal(total_sold) / Decimal(period_days))
            d_old = to_demand(profile.current_demand)

            # D_new = alpha * A + (1 - alpha) * D_old
            raw_new = (alpha_used * actual_daily) + (
                (Decimal("1.00") - alpha_used) * d_old
            )
            clamped_new = max(
                to_demand(profile.min_demand),
                min(to_demand(profile.max_demand), to_demand(raw_new)),
            )
```

Сброс (`reset_demand`) возвращает `current_demand = base_demand` и `alpha = 0.30`, добавляя запись в `DemandAdaptationLog`, но **не удаляя** ни прошлые продажи, ни историю адаптаций.

---

## 10. Frontend: React Hooks, TypeScript, TanStack Query и Визуальный мир

**Простыми словами:**
- **TypeScript** — страховка, которая заранее предупреждает, если frontend ждёт поле `balance`, а backend присылает `cash_balance`.
- **React Hooks** (`useState`, `useMemo`, кастомные `useStores`, `useFinanceSummary`) — способ хранить состояние интерфейса (поиск, фильтры, корзина) и перерисовывать экран только там, где данные изменились.
- **TanStack Query** — умный менеджер запросов: после любой закупки, продажи или симуляции мы вызываем `qc.invalidateQueries()`, и все графики, KPI, склад и полки магазина синхронно обновляются с сервера без ручного пересчёта формул на клиенте.

Реальный фрагмент из `frontend/src/hooks/useShopData.ts`:

```typescript
export function useInvalidateAll() {
  const qc = useQueryClient()
  return () => {
    qc.invalidateQueries()
  }
}

export function useCreatePurchase() {
  const invalidateAll = useInvalidateAll()
  return useMutation({
    mutationFn: api.createPurchase,
    onSuccess: invalidateAll,
  })
}
```

**Визуальный мир (`StoreWorldCanvas.tsx`):** Вместо статичной картинки построен интерактивный изометрический SVG-магазин. Количество блоков на каждой полке (`Beverages`, `Bakery`, `Snacks`, `Produce`, `Dairy`) и количество коробок на складе вычисляются напрямую из реального ответа `/api/v1/inventory`. При переходе от Ларька к Магазину и Торговой Сети меняется геометрия, цветовая тема, число полок и число касс.

---

## 11. Централизованная обработка ошибок

**Простыми словами:** Если что-то пошло не так (например, не хватило денег в кассе), пользователь видит понятное сообщение на экране, а не пугающий технический стек-трейс базы данных.

**Техническая суть:** В `backend/app/core/exceptions.py` определена иерархия доменных исключений (`AppError`, `NotFoundError`, `InsufficientFundsError`, `InsufficientStockError`, `BusinessRuleError`) и глобальные обработчики FastAPI. Любая ошибка возвращается в едином JSON-формате `{"error": {"code": "...", "message": "...", "details": {...}}}`, а необработанные ошибки БД маскируются безопасным ответом `500` без утечки SQL-запросов.

На frontend `ApiClientError` (`frontend/src/services/api.ts`) автоматически извлекает `error.message` и показывает его через `ToastProvider`.

---

## 12. Тестирование (Pytest)

**Простыми словами:** Автотесты — это робот-контролёр, который за 4 секунды прогоняет все критические сценарии (покупка, продажа, нехватка денег, атомарность, симуляция с одинаковым seed, автоматизация, адаптация, перезапуск БД, несколько магазинов) и доказывает, что бизнес-логика работает без ошибок.

**Техническая суть:** Фикстуры в `backend/tests/conftest.py` создают временную SQLite-базу в `tmp_path` для каждого теста, переопределяют `get_db` и удаляют временный движок после теста. Боевая БД `shop_tycoon.db` никогда не затрагивается.

---

## 13. Производительность, Безопасность, Ограничения и Улучшения

### Производительность
- Добавлены составные индексы (`ix_operations_store_created`, `ix_inventories_store_product`, `ix_fin_tx_store_type`) для быстрой фильтрации больших журналов операций.
- Используется `joinedload(...)` для предотвращения проблемы N+1 запросов при загрузке операций с товарами и остатков с каталогом.
- Серверная пагинация (`page`, `page_size`) на таблицах товаров, склада, операций и транзакций.
- Ограничения безопасности в симуляции: максимум 30 дней и 2000 операций за один запуск (`MAX_SIMULATION_DAYS_PER_RUN`, `MAX_OPERATIONS_PER_SIMULATION`).

### Безопасность
- SQLAlchemy параметризует все SQL-запросы (защита от SQL-инъекций).
- Pydantic валидирует типы, длины строк и положительные диапазоны чисел.
- Явный список `CORS_ORIGINS` вместо открытых wildcard-настроек с credentials.
- В `.gitignore` исключены `.env`, локальные `.db`, `.venv`, `node_modules`.

### Известные ограничения и возможные улучшения
1. **Переход на PostgreSQL:** Для многопользовательского продакшена достаточно заменить `DATABASE_URL` на PostgreSQL и добавить `SELECT ... FOR UPDATE` при списании остатков под высокой конкурентной нагрузкой.
2. **Аутентификация (JWT / OAuth2):** Добавление таблицы `users` и привязки магазинов к аккаунту игрока.
3. **Расширенная аналитика и ценообразование:** Динамические скидки на товары с истекающим сроком годности, сезонность спроса, экспорт отчётов в CSV/PDF.
---

## 14. PostgreSQL, Docker, Neon, Миграция данных и Входная точка React (Архитектурный апгрейд v2.0)

После первичной реализации проект прошёл инженерный рефакторинг: frontend приведён к классической структуре Vite + React + TypeScript, а backend переведён с SQLite на серверную БД **PostgreSQL 16** с поддержкой **Docker** и облачного **Neon**. Ниже — подробное объяснение каждого ключевого понятия для начинающего и опытного разработчика.

### 14.1 Почему используется PostgreSQL и чем он отличается от SQLite

**Простыми словами:** SQLite — это удобный бумажный блокнот в одном файле на столе одного человека. PostgreSQL — это полноценное банковское хранилище с охраной, очередью клиентов, строгим контролем типов и возможностью одновременно обслуживать десятки пользователей.

**Техническая суть:**
| Критерий | SQLite | PostgreSQL 16 |
|---|---|---|
| Архитектура | Встроенная библиотека, 1 файл `.db` | Отдельный сетевой сервер БД (TCP порт `5432`) |
| Типизация | Динамическая («affinity» — можно случайно записать текст в числовую колонку) | Строгая (`NUMERIC(12,2)`, `BOOLEAN`, `TIMESTAMPTZ` проверяются на уровне движка) |
| Конкурентная запись | Блокировка всего файла на запись | MVCC (многоверсионность) + блокировки на уровне строк (`ROW LOCK`) |
| Внешние ключи | Отключены по умолчанию (`PRAGMA foreign_keys=ON`) | Всегда включены и строго проверяются |
| Облако и масштабирование | Не подходит для распределённых облачных сервисов | Стандарт индустрии (Neon, AWS RDS, Supabase, Cloud SQL) |

### 14.2 Что такое Neon

**Простыми словами:** Neon — это «облачный PostgreSQL по подписке как электричество»: вам не нужно арендовать и настраивать Linux-сервер. Когда приложением никто не пользуется, вычислительный узел сам «засыпает» (scale-to-zero), а при первом запросе мгновенно просыпается, причём все данные надёжно лежат в облачном хранилище.

**Техническая суть:** Neon разделяет хранение данных и вычисления и выдаёт **две строки подключения** к одной и той же базе:
- **Pooled (`DATABASE_URL`, хост с `-pooler`)** — проходит через PgBouncer в transaction mode; идеально подходит для обычных HTTP-запросов веб-приложения.
- **Direct / Unpooled (`DATABASE_URL_UNPOOLED`, без `-pooler`)** — прямое соединение с PostgreSQL; обязательно используется для DDL-миграций **Alembic** и массового переноса данных, так как миграции опираются на состояние сессии и блокировки транзакций.

### 14.3 Что такое Docker Volume

**Простыми словами:** Контейнер Docker — как съёмная квартира: если её пересоздать, всё внутри обнулится. **Docker Volume** (`shop_tycoon_pgdata`) — это ваш собственный внешний сейф, пристёгнутый к квартире: даже если остановить и удалить контейнер командой `docker compose down`, при следующем `docker compose up -d db` сейф подключается обратно, и все магазины, остатки и операции остаются на месте.

Реальный фрагмент из `docker-compose.yml`:
```yaml
services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    volumes:
      - shop_tycoon_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-shop_user} -d ${POSTGRES_DB:-shop_tycoon}"]
```
*(Команда `docker compose down -v` удаляет volume — её используют только для осознанного полного сброса базы.)*

### 14.4 Как работает `DATABASE_URL`

**Простыми словами:** Это полный почтовый адрес базы данных в одной строке: «каким транспортом ехать, с каким пропуском войти, по какому адресу и в какую комнату».

**Техническая суть:**
`postgresql+psycopg://shop_user:shop_password@localhost:5432/shop_tycoon?sslmode=require`
- `postgresql+psycopg` — диалект SQLAlchemy (`postgresql`) + современный драйвер **psycopg 3**.
- `shop_user:shop_password` — логин и пароль (хранятся только в `.env`, никогда не коммитятся в Git и маскируются через `mask_database_url` в логах).
- `localhost:5432` — адрес и порт (или `db:5432` внутри Docker-сети, или `<endpoint>-pooler...neon.tech` в облаке Neon).
- `shop_tycoon` — имя базы данных.
- `?sslmode=require` — обязательное шифрование TLS для облачного Neon.

Реальный фрагмент валидации из `backend/app/core/config.py`:
```python
    if url.startswith("sqlite"):
        raise ValueError(
            f"{field_name} must point to PostgreSQL, not SQLite. "
            "Start local PostgreSQL via `docker compose up -d db` or configure Neon in backend/.env."
        )
    if parsed.hostname.endswith(".neon.tech"):
        query_params = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query_params.setdefault("sslmode", "require")
        url = urlunparse(parsed._replace(query=urlencode(query_params)))
```

### 14.5 SQLAlchemy Engine, Session и Alembic

- **Engine (`backend/app/database/session.py`):** пул физических TCP-соединений к PostgreSQL. Мы включили `pool_pre_ping=True` и `pool_recycle=300` — перед выдачей соединения из пула SQLAlchemy проверяет его живость, благодаря чему приложение автоматически восстанавливается после перезапуска Docker-контейнера или выхода Neon из режима scale-to-zero.
- **Session (`get_db`):** единица работы (*Unit of Work*) на один HTTP-запрос: отслеживает изменения объектов, открывает транзакцию, выполняет `commit()` или `rollback()` и гарантированно возвращает соединение обратно в пул в блоке `finally`.
- **Alembic вместо `Base.metadata.create_all()`:** `create_all()` умеет только создавать отсутствующие таблицы, но не умеет добавлять колонки, менять типы или откатывать изменения в продакшене. Поэтому `create_all()` удалён из `app/main.py`, а при старте проверяется реальная схема (`verify_schema_migrated()`), управляемая версионируемыми файлами в `backend/alembic/versions/`.

### 14.6 Как работает миграция данных SQLite → PostgreSQL и целостность

Скрипт `backend/scripts/migrate_sqlite_to_postgres.py` переносит данные безопасно в 5 шагов:
1. Открывает исходный `shop_tycoon.db` строго в режиме **только чтение** (`file:...?mode=ro`), предварительно сохранив резервную копию в `backend/backups/`.
2. Читает все 13 прикладных таблиц в строгом **топологическом порядке зависимостей внешних ключей** (`stores`, `suppliers`, `game_days` → `products` → `operations` → `operation_items`, `finance_transactions` и т.д.).
3. Явно конвертирует типы: `NUMERIC` → `Decimal(str(val))`, `0/1` → `bool`, строки дат → UTC `datetime`, сохраняет все `NULL` и оригинальные первичные ключи `id`.
4. Вставляет все записи внутри **одной транзакции PostgreSQL** (`with pg_engine.begin():`) и сразу синхронизирует PostgreSQL-последовательности (`SELECT setval(pg_get_serial_sequence(...), MAX(id), true)`), чтобы новые записи не конфликтовали с перенесёнными `id`.
5. Сверят количество строк по каждой из 13 таблиц и точную сумму финансового регистра (`SUM(finance_transactions.amount)`), после чего формирует отчёт `docs/DATABASE_MIGRATION_REPORT.md`. Повторный запуск скрипта идемпотентен и не создаёт дубликатов.

### 14.7 Почему Frontend не подключается к PostgreSQL напрямую

**Простыми словами:** Браузер пользователя — открытая среда, в которой любой может нажать F12 и прочитать весь JavaScript-код. Если бы frontend ходил в базу напрямую, любой посетитель увидел бы пароль от PostgreSQL и смог бы сам начислить себе миллион долларов или удалить все таблицы.

**Техническая суть:** Все запросы идут через REST API (`frontend/src/services/api.ts` → FastAPI). Backend выступает единым шлюзом безопасности, валидации, транзакций и бизнес-правил (атомарная проверка остатков и баланса, `Decimal`-учёт, аудит).

### 14.8 Входная точка React-приложения: как связаны `index.html`, `main.tsx` и `App.tsx`

**Простыми словами:** `index.html` — это пустая сцена с единственным контейнером `<div id="root">`. `main.tsx` — режиссёр, который находит эту сцену, подключает глобальные стили и выводит на неё главный спектакль `<App />`. А `App.tsx` — корневой каркас, который оборачивает приложение в общие провайдеры (`QueryClientProvider` для кэша API и `ToastProvider` для уведомлений) и передаёт управление макету `AppLayout.tsx`.

Реальный код `frontend/src/main.tsx`:
```tsx
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import './index.css'
import './App.css'

const rootElement = document.getElementById('root')
if (!rootElement) {
  throw new Error('Root element #root was not found in index.html.')
}

createRoot(rootElement).render(
  <StrictMode>
    <App />
  </StrictMode>
)
```

Реальный код `frontend/src/App.tsx`:
```tsx
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ToastProvider } from './components/common/ToastProvider'
import { AppLayout } from './components/layout/AppLayout'

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AppLayout />
      </ToastProvider>
    </QueryClientProvider>
  )
}
```
Такое разделение отвечает стандарту Vite + React: `main.tsx` отвечает только за монтирование в DOM, `App.tsx` — за глобальные провайдеры, `AppLayout.tsx` — за навигацию и каркас, а страницы в `src/pages/` — за конкретные экраны.
