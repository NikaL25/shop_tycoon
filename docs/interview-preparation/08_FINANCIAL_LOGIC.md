# 08. Финансовая система и бухгалтерская модель (`08_FINANCIAL_LOGIC.md`)

> **Зачем учить этот файл наизусть:** Финансовый модуль — главный показатель уровня Junior+ / Middle в Shop Tycoon. Если ты уверенно объяснишь разницу между **Cash Flow** и **Net Profit**, как считается **Weighted Average Cost (COGS)**, почему вывод владельца не уменьшает прибыль и как работает **6-пунктовая сверка**, интервьюер сразу поймёт, что перед ним сильный инженер.

---

## Уровень 1 — Простыми словами (на примере кофейного ларька)

Представь, ты открыл ларёк и положил в кассу **\$100**.
1. **Ты купил 10 стаканов кофе по \$2 = \$20.**
   - В кассе осталось **\$80**, но на полке стоит товар на **\$20**.
   - Стал ли ты беднее? **Нет!** Ты просто поменял \$20 бумажками на \$20 кофе. Поэтому твоя **прибыль = \$0**, а не −\$20!
2. **Пришёл покупатель и купил 4 стакана кофе по \$5 = \$20.**
   - Выручка (`Revenue`) = **\$20**.
   - Себестоимость этих 4 стаканов (`COGS`) = `4 × $2` = **\$8**.
   - Валовая прибыль (`Gross Profit`) = `$20 − $8` = **\$12**.
   - В кассе стало `$80 + $20` = **\$100**, на полке осталось 6 стаканов на **\$12**.
3. **В конце дня ты заплатил \$5 за электричество (Operating Expense).**
   - В кассе стало **\$95**.
   - Чистая прибыль (`Net Profit`) = `$12 − $5` = **\$7**.
4. **Ты забрал себе \$10 в карман (Owner Withdrawal).**
   - В кассе магазина стало **\$85**.
   - Уменьшилась ли прибыль самого бизнеса? **Нет!** Бизнес как заработал **\$7**, так и заработал; просто владелец забрал \$10 из капитала.
5. **Проверяем сверку (Активы = Капитал):**
   - **Активы (что есть в бизнесе):** Касса `\$85` + Склад `\$12` = **\$97**.
   - **Капитал (откуда взялись деньги):** Начальный капитал `\$100` + Чистая прибыль `\$7` − Вывод владельца `\$10` = **\$97**.
   - **\$97 == \$97!** Расхождение **\$0.00**.

---

## Уровень 2 — Техническая реализация в коде

### 1. Все 9 финансовых показателей и их точные формулы (`backend/app/services/finance_service.py`)

| Показатель | Поле JSON | Формула | Источник в PostgreSQL |
|---|---|---|---|
| **Начальный капитал** | `initial_capital` | $\sum \text{amount}$ (`initial_capital`) | `finance_transactions` |
| **Денежный баланс** | `cash_balance` | $\text{Initial} + \text{Sales} - \text{Purchases} - \text{OpEx} - \text{Withdrawals}$ | `SUM(finance_transactions.amount)` |
| **Выручка** | `revenue` | $\sum \text{amount}$ (`sale_income`) | `finance_transactions` |
| **Себестоимость (COGS)** | `cogs` | $\sum (\text{qty} \times \text{unit\_cost\_snapshot})$ по всем продажам | `operation_items JOIN operations` |
| **Валовая прибыль** | `gross_profit` | $\text{Revenue} - \text{COGS}$ | Вычисляется в `FinanceService` |
| **Операционные расходы** | `operating_expenses` | $|\sum \text{amount}|$ (`operating_expense`) | `finance_transactions` |
| **Чистая прибыль** | `net_profit` | $\text{Gross Profit} - \text{Operating Expenses}$ | Вычисляется в `FinanceService` |
| **Закупки** | `purchases_total` | $|\sum \text{amount}|$ (`purchase_payment`) | `finance_transactions` |
| **Стоимость склада** | `inventory_value` | $\sum (\text{inv.quantity} \times \text{inv.avg\_unit\_cost})$ | `inventories` |
| **Выводы владельца** | `owner_withdrawals` | $|\sum \text{amount}|$ (`owner_withdrawal`) | `finance_transactions` |

### 2. Средневзвешенная себестоимость и неизменяемость истории

**При закупке (`backend/app/services/purchase_service.py`):**
```python
prev_value = Decimal(stock_before) * Decimal(inv.avg_unit_cost)
new_value = prev_value + (Decimal(qty) * unit_price)
inv.quantity = stock_after
inv.avg_unit_cost = to_unit_cost(new_value / Decimal(stock_after))
```
- Пример: на складе было 10 кофе по `$1.80` (`$18.00`), докупили ещё 10 по `$2.20` (`$22.00`). Новая `avg_unit_cost = ($18 + $22) / 20 = $2.0000`.
- Хранится в `Numeric(12, 4)` (4 знака после запятой) — защищает от дрейфа округления.

**При продаже (`backend/app/services/sales_service.py`):**
```python
cost_snapshot = (
    to_unit_cost(inv.avg_unit_cost)
    if Decimal(inv.avg_unit_cost) > ZERO
    else to_unit_cost(product.base_purchase_price)
)
inv.quantity = stock_after
if stock_after == 0:
    inv.avg_unit_cost = Decimal("0.0000")
```
- Этот `cost_snapshot` навсегда записывается в `operation_items.unit_cost_snapshot`.
- Поэтому, если завтра админ поменяет `products.base_purchase_price` или `base_selling_price`, **ни одна старая продажа, выручка и COGS не изменятся**!

### 3. Как работает 6-пунктовая сверка (`FinanceService.reconcile`)

Метод `FinanceService.reconcile(db, store_id)` запускается на экране Finance (`GET /api/v1/finance/reconcile`) и в автотестах. Он проверяет 6 независимых инвариантов:

1. **`Initial Capital Match`:** `SUM(stores.initial_capital)` == `SUM(finance_transactions WHERE type='initial_capital')`.
2. **`Cash Balance vs Ledger Sum`:** формульный баланс == сырой `SUM(finance_transactions.amount)` И баланс `>= 0`.
3. **`Sales Revenue vs Line Items`:** `SUM(sale_income)` == `SUM(operation_items.total_amount WHERE op='sale')`.
4. **`COGS Snapshot Integrity`:** `summary.cogs` == прямой пересчёт `SUM(qty * unit_cost_snapshot)` по всем продажам.
5. **`Inventory Stock & Zero Negative Check`:**
   - Количество строк `inventories` с `quantity < 0` равно `0`.
   - Фактическая сумма единиц на складе `SUM(inventories.quantity)` == `(SUM купленных единиц − SUM проданных единиц)`.
6. **`Accounting Equation (Assets = Equity)`:**
   $$\text{Cash Balance} + \text{Inventory Value} = \text{Initial Capital} + \text{Net Profit} - \text{Owner Withdrawals}$$
   Допуск `<= Decimal("0.02")` на субцентовое округление средневзвешенной цены; на реальных данных расхождение составляет ровно **`$0.00`**.

### 4. Реальные цифры из нашей перенесённой PostgreSQL БД (проверенные на живом сервере)
После демо-сценария (5 дней) и пост-миграционной проверки:
- `Initial Capital` = `$1,500.00`
- `Cash Balance` = `$1,595.10`
- `Inventory Value` = `$69.20` → **Assets = `$1,664.30`**
- `Revenue` = `$476.60`, `COGS` = `$187.30` → `Gross Profit` = `$289.30`
- `Operating Expenses` = `$75.00` → `Net Profit` = `$214.30`
- `Owner Withdrawals` = `$50.00`
- **Equity** = `$1,500.00 + $214.30 - $50.00` = **`$1,664.30`**!
- Разница: **`$0.00`**!

### 5. Атомарность: что произойдёт при ошибке в середине операции?
- **Закупка (`PurchaseService.execute_purchase`):** все проверки (магазин, товары, `balance_before >= total_cost`) идут ДО записи; затем все `INSERT`/`UPDATE` выполняются внутри `with db.begin_nested():`. При любой ошибке `except` вызывает `db.rollback()`, и ни одна таблица не изменяется.
- **Продажа (`SalesService.execute_sale`):** Фаза 1 собирает `requested_by_product` по всей корзине и проверяет наличие каждого товара. Если у 2-го товара из 5 не хватает даже 1 штуки — выбрасывается `InsufficientStockError`, и 1-й товар **не списывается**. Фаза 2 также обёрнута в `with db.begin_nested():` + `db.rollback()`.
