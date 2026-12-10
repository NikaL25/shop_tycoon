# 09. Самые сложные алгоритмы: Симуляция, Автоматизация и Адаптация спроса (`09_AUTOMATION_AND_ADAPTATION.md`)

---

## 1. Генерация игровых дней (`SimulationService` — `backend/app/services/simulation_service.py`)

### Уровень 1 — Простыми словами
Вместо того чтобы вручную пробивать 100 чеков, игрок нажимает «Simulate 5 Days» и может указать секретное число (`seed`, например `2026`). В каждый игровой день в каждый открытый магазин приходят покупатели, выбирают популярные товары, платят на кассе (через ту же самую кассу, что и вручную!), в конце дня магазин платит аренду и проверяет правила автозаказа. Если завтра заново запустить те же 5 дней с тем же `seed=2026` на таком же складе — результат совпадёт до цента.

### Уровень 2 — Пошаговый разбор алгоритма `SimulationService.run_days`

1. **Защита от перегрузки (DoS / бесконечной генерации):**
   - `days` ограничен диапазоном `1..30` (`settings.max_simulation_days_per_run`).
   - Общий бюджет продаж `operations_budget = settings.max_operations_per_simulation` (`2000`).
2. **Воспроизводимый генератор:**
   ```python
   seed_used = seed if seed is not None else random.randint(1, 999_999)
   rng = random.Random(seed_used)
   ```
   Используется **локальный экземпляр `random.Random(seed_used)`**, а не глобальный модуль `random` — параллельные запросы и тесты никогда не сбивают последовательность друг друга.
3. **Цикл по дням и активным магазинам:**
   - Увеличивает `business_state.current_day += 1`, создаёт запись `GameDay`.
   - Загружает `DemandProfile` магазина и умножает `current_demand` на множитель уровня (`LEVEL_TRAFFIC_MULTIPLIER`: Lvl 1 = `1.00`, Lvl 2 = `1.35`, Lvl 3 = `1.55`).
   - Рассчитывает количество посетителей: `base_customers = max(4, round(total_expected_units / 2.2))`, умножает на `rng.uniform(0.82, 1.18)` и ограничивает `[3, 45]`.
4. **Поведение каждого покупателя:**
   - Размер корзины: `rng.choices([1, 2, 3], weights=[0.55, 0.32, 0.13])`.
   - Выбор товаров: `rng.choices(active_profiles, weights=weights, k=basket_size)` — **товары с более высоким `current_demand` попадают в корзину чаще!** Так адаптация спроса напрямую влияет на будущие продажи.
   - Обработка остатков:
     - Если `avail >= want_qty` → покупает всё желаемое.
     - Если `0 < avail < want_qty` → покупает доступный остаток, а разницу `want_qty - avail` записывает в `missed_by_product` и увеличивает `missed_sales`.
     - Если `avail == 0` → упущенный спрос (`missed_sales += 1`).
   - **Ключевое архитектурное правило:** если корзина непустая, продажа создаётся **строго через `SalesService.execute_sale(..., source="simulation", game_day_id=game_day.id, commit=False)`**. Никакого обхода бизнес-логики!
5. **Безопасное списание дневной аренды:**
   ```python
   avail_cash = FinanceService.get_cash_balance(db, store.id)
   charge = min(avail_cash, daily_cost)
   if charge > ZERO:
       FinanceService.record_operating_expense(..., amount=charge, source="simulation", commit=False)
   ```
   Благодаря `min(avail_cash, daily_cost)` даже в убыточную неделю касса магазина никогда не уйдёт в отрицательный баланс!
6. **Сохранение дня и автоматизация:**
   - Сохраняет `summary_json` (разбивка по магазинам, проданным и упущенным товарам) и делает `db.commit()`.
   - Если `run_automation_daily=True`, вызывает `AutomationService.run_check(db, game_day_id=game_day.id)`.

---

## 2. Автоматизация закупок (`AutomationService` — `backend/app/services/automation_service.py`)

### Уровень 1 — Простыми словами
Ты нанимаешь помощника и даёшь ему правило: *«Если кофе на полке меньше 15 штук — сам закажи у поставщика 30 штук»*. Помощник проверяет полку, заказывает товар по обычным правилам магазина и записывает отчёт в журнал. Если денег в кассе не хватает — помощник честно пишет: «Заказ НЕ выполнен, не хватило денег».

### Уровень 2 — Пошаговый разбор реализации

1. **Хранение правил (`automation_rules`):**
   - `UniqueConstraint("store_id", "product_id")` — на один товар в одном магазине может быть только одно правило (исключает конфликтующие правила).
   - Поддерживаются полный CRUD (`create_rule`, `update_rule`, `delete_rule`, переключение `is_active`).
2. **Проверка условий и защита от дублей (`AutomationService.run_check`):**
   ```python
   processed_pairs: set[tuple[int, int]] = set()
   for rule in rules:
       pair = (rule.store_id, rule.product_id)
       if pair in processed_pairs:
           skipped += 1
           continue
       processed_pairs.add(pair)
   ```
   - Если `current_stock >= rule.minimum_quantity` → `skipped += 1`, лог не засоряется.
   - Если `current_stock < rule.minimum_quantity`:
     - Вызывается `PurchaseService.execute_purchase(..., source="automation", game_day_id=game_day_id, commit=True)`.
     - При успехе создаётся `AutomationLog(status="EXECUTED", operation_id=op.id, stock_at_check=current_stock, ...)`.
     - При `InsufficientFundsError` (или другом `AppError`) исключение перехватывается, цикл **не падает**, а в БД сохраняется `AutomationLog(status="FAILED", operation_id=None, estimated_cost=est_cost, message=exc.message)`.
3. **Почему повторная проверка сразу после заказа не срабатывает второй раз?**
   Потому что `PurchaseService` уже увеличил `Inventory.quantity` (например, с `12` до `42`), и при следующей проверке условие `42 < 15` ложно! Это подтверждено тестом `test_automation_executes_via_purchase_service_and_logs_failures`.

---

## 3. Адаптация спроса (`DemandAdaptationService` — `backend/app/services/demand_service.py`)

### Уровень 1 — Простыми словами
Сначала ты предполагал, что в день будут покупать **6.5 чашек кофе**. Прошла неделя, и оказалось, что реально покупали по **4.0 чашки в день**. Если резко поменять прогноз на 4.0, он будет дёргаться от каждого случайного дождливого дня. Поэтому мы плавно сдвигаем прогноз на 30% (`alpha = 0.30`) в сторону факта: `0.3 × 4.0 + 0.7 × 6.5 = 5.75 чашек/день`. Прошлые чеки при этом вообще не трогаются — новый прогноз работает только для будущих дней!

### Уровень 2 — Математическая и техническая суть

- **Честность формулировки (важно на собеседовании!):** Это **экспоненциальное сглаживание (Simple Exponential Smoothing)** — классический детерминированный статистический алгоритм прогнозирования временных рядов, **НЕ AI и НЕ ML-модель**. Это явно написано и в `DemandAdaptationService.ALGORITHM_EXPLANATION`, и прямо на экране `DemandPage.tsx`.
- **Формула:**
  $$D_{\text{new}} = \alpha \cdot A + (1 - \alpha) \cdot D_{\text{old}}$$
  где:
  - $A$ (`actual_daily`) = `SUM(operation_items.quantity за последние lookback_days) / period_days`
  - $D_{\text{old}}$ = `profile.current_demand`
  - $\alpha$ (`adaptation_factor`) = по умолчанию `0.30` (выбирается в UI: `0.20` / `0.30` / `0.50`, валидация `0 < alpha <= 1`).
- **Ограничение допустимых значений (Clamping):**
  ```python
  clamped_new = max(
      to_demand(profile.min_demand),
      min(to_demand(profile.max_demand), to_demand(raw_new)),
  )
  ```
  Зачем? Если товар пару дней был на нуле и продаж было `0`, прогноз не должен обнулиться до `0.00` (иначе товар навсегда исчез бы из весов `SimulationService`!). Нижняя граница `min_demand = 0.50` и верхняя `max_demand = 40.00` сохраняют устойчивость симуляции.
- **Прозрачность (`demand_adaptation_logs`):** каждая итерация записывает `previous_demand`, `actual_demand`, `new_demand`, `adaptation_factor`, `period_days` и человекочитаемое объяснение `reason`.
- **Неразрушающий сброс (`reset_demand`):**
  - Возвращает `current_demand = base_demand` и `adaptation_factor = 0.30`.
  - Дописывает новую строку в `demand_adaptation_logs` с причиной `"Forecast parameters manually reset to baseline demand. Past operations were preserved."`.
  - **Не удаляет** ни продажи, ни операции, ни прошлые записи адаптации!
