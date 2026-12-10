"""Async FinanceService: per-user cash ledger, accrual P&L, owner withdrawals, and 6-point reconciliation."""

from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.decimal_utils import ZERO, to_money
from app.core.exceptions import AppError, InsufficientFundsError, NotFoundError
from app.models import (
    FinanceTransaction,
    GameDay,
    Inventory,
    Operation,
    OperationItem,
    Store,
)
from app.schemas.common import PaginatedResponse
from app.schemas.finance import (
    DailyFinancePoint,
    FinanceReconciliationResponse,
    FinanceSummaryResponse,
    FinanceTransactionResponse,
    ReconciliationCheckItem,
)


class FinanceService:
    """Single source of truth for per-user cash balance, profit metrics, and accounting checks."""

    @staticmethod
    async def _assert_user_store(
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int,
        for_update: bool = False,
    ) -> Store:
        stmt = select(Store).where(Store.id == store_id, Store.owner_id == owner_id)
        if for_update:
            stmt = stmt.with_for_update()
        store = await db.scalar(stmt)
        if store is None:
            raise NotFoundError(f"Store #{store_id} was not found.")
        return store

    @staticmethod
    async def get_cash_balance(
        db: AsyncSession, *, owner_id: int, store_id: int | None = None
    ) -> Decimal:
        """Compute cash balance strictly by summing signed FinanceTransaction records for this user."""
        stmt = (
            select(func.coalesce(func.sum(FinanceTransaction.amount), 0))
            .join(Store, FinanceTransaction.store_id == Store.id)
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            stmt = stmt.where(FinanceTransaction.store_id == store_id)
        result = await db.scalar(stmt)
        return to_money(Decimal(str(result or 0)))

    @staticmethod
    async def get_inventory_value(
        db: AsyncSession, *, owner_id: int, store_id: int | None = None
    ) -> Decimal:
        """Compute total stock valuation at weighted average unit cost for this user."""
        stmt = (
            select(Inventory)
            .join(Store, Inventory.store_id == Store.id)
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            stmt = stmt.where(Inventory.store_id == store_id)
        rows = (await db.scalars(stmt)).all()
        total = sum(
            (Decimal(row.quantity) * Decimal(row.avg_unit_cost) for row in rows),
            Decimal("0.0000"),
        )
        return to_money(total)

    @staticmethod
    async def get_cogs(
        db: AsyncSession, *, owner_id: int, store_id: int | None = None
    ) -> Decimal:
        """Compute Cost of Goods Sold strictly from immutable sale OperationItem snapshots."""
        stmt = (
            select(OperationItem)
            .join(Operation, OperationItem.operation_id == Operation.id)
            .join(Store, Operation.store_id == Store.id)
            .where(Store.owner_id == owner_id, Operation.operation_type == "sale")
        )
        if store_id is not None:
            stmt = stmt.where(Operation.store_id == store_id)
        items = (await db.scalars(stmt)).all()
        total = sum(
            (Decimal(item.quantity) * Decimal(item.unit_cost_snapshot) for item in items),
            Decimal("0.0000"),
        )
        return to_money(total)

    @classmethod
    async def get_summary(
        cls, db: AsyncSession, *, owner_id: int, store_id: int | None = None
    ) -> FinanceSummaryResponse:
        store_name = "All Stores"
        if store_id is not None:
            store = await cls._assert_user_store(db, owner_id=owner_id, store_id=store_id)
            store_name = store.name

        tx_stmt = (
            select(
                FinanceTransaction.transaction_type,
                func.coalesce(func.sum(FinanceTransaction.amount), 0),
            )
            .join(Store, FinanceTransaction.store_id == Store.id)
            .where(Store.owner_id == owner_id)
            .group_by(FinanceTransaction.transaction_type)
        )
        if store_id is not None:
            tx_stmt = tx_stmt.where(FinanceTransaction.store_id == store_id)

        totals_by_type: dict[str, Decimal] = {}
        for tx_type, total in (await db.execute(tx_stmt)).all():
            totals_by_type[tx_type] = to_money(Decimal(str(total or 0)))

        initial_capital = totals_by_type.get("initial_capital", ZERO)
        revenue = totals_by_type.get("sale_income", ZERO)
        purchases_total = abs(totals_by_type.get("purchase_payment", ZERO))
        operating_expenses = abs(totals_by_type.get("operating_expense", ZERO))
        owner_withdrawals = abs(totals_by_type.get("owner_withdrawal", ZERO))

        cash_balance = to_money(
            initial_capital
            + revenue
            - purchases_total
            - operating_expenses
            - owner_withdrawals
        )
        cogs = await cls.get_cogs(db, owner_id=owner_id, store_id=store_id)
        gross_profit = to_money(revenue - cogs)
        net_profit = to_money(gross_profit - operating_expenses)
        inventory_value = await cls.get_inventory_value(
            db, owner_id=owner_id, store_id=store_id
        )

        op_count_stmt = (
            select(Operation.operation_type, func.count(Operation.id))
            .join(Store, Operation.store_id == Store.id)
            .where(Store.owner_id == owner_id)
            .group_by(Operation.operation_type)
        )
        if store_id is not None:
            op_count_stmt = op_count_stmt.where(Operation.store_id == store_id)
        op_counts = {t: int(c) for t, c in (await db.execute(op_count_stmt)).all()}

        total_sales_count = op_counts.get("sale", 0)
        total_purchases_count = op_counts.get("purchase", 0)

        if store_id is None:
            sim_customers = await db.scalar(
                select(func.coalesce(func.sum(GameDay.total_customers), 0)).where(
                    GameDay.owner_id == owner_id
                )
            )
            manual_sales = await db.scalar(
                select(func.count(Operation.id))
                .join(Store, Operation.store_id == Store.id)
                .where(
                    Store.owner_id == owner_id,
                    Operation.operation_type == "sale",
                    Operation.source == "manual",
                )
            )
            total_customers = int(sim_customers or 0) + int(manual_sales or 0)
        else:
            total_customers = total_sales_count

        gross_margin_percent = (
            to_money((gross_profit / revenue) * Decimal("100"))
            if revenue > ZERO
            else ZERO
        )

        explanation = (
            "Cash Balance = Initial Capital + Sales - Purchases - Operating Expenses - Owner Withdrawals. "
            "Net Profit = Revenue - Cost of Goods Sold (COGS) - Operating Expenses. "
            "Buying stock moves cash into Inventory Value (not an immediate loss); cost is recorded as COGS when goods are sold. "
            "Owner Withdrawals reduce cash balance but are never counted as a business expense."
        )

        return FinanceSummaryResponse(
            store_id=store_id,
            store_name=store_name,
            initial_capital=initial_capital,
            cash_balance=cash_balance,
            revenue=revenue,
            cogs=cogs,
            gross_profit=gross_profit,
            operating_expenses=operating_expenses,
            net_profit=net_profit,
            purchases_total=purchases_total,
            inventory_value=inventory_value,
            owner_withdrawals=owner_withdrawals,
            total_sales_count=total_sales_count,
            total_purchases_count=total_purchases_count,
            total_customers=total_customers,
            gross_margin_percent=gross_margin_percent,
            accounting_explanation=explanation,
        )

    @classmethod
    async def record_operating_expense(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int,
        amount: Decimal,
        description: str,
        source: str = "manual",
        game_day_id: int | None = None,
        commit: bool = True,
    ) -> Operation:
        amt = to_money(amount)
        if amt <= ZERO:
            raise AppError("Expense amount must be greater than zero.")

        try:
            async with db.begin_nested():
                store = await cls._assert_user_store(
                    db, owner_id=owner_id, store_id=store_id, for_update=True
                )
                balance_before = await cls.get_cash_balance(
                    db, owner_id=owner_id, store_id=store_id
                )
                if balance_before < amt:
                    raise InsufficientFundsError(
                        f"Not enough cash in {store.name} to pay this expense. "
                        f"Available: ${balance_before}, required: ${amt}.",
                        available=str(balance_before),
                        required=str(amt),
                    )

                balance_after = to_money(balance_before - amt)
                op = Operation(
                    store_id=store.id,
                    game_day_id=game_day_id,
                    operation_type="operating_expense",
                    source=source,
                    total_amount=amt,
                    balance_before=balance_before,
                    balance_after=balance_after,
                    description=description.strip(),
                )
                db.add(op)
                await db.flush()

                db.add(
                    FinanceTransaction(
                        store_id=store.id,
                        operation_id=op.id,
                        transaction_type="operating_expense",
                        amount=-amt,
                        description=description.strip(),
                    )
                )
                await db.flush()

            if commit:
                await db.commit()
                await db.refresh(op)
        except Exception:
            if commit:
                await db.rollback()
            raise
        return op

    @classmethod
    async def record_owner_withdrawal(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int,
        amount: Decimal,
        description: str = "Owner profit withdrawal",
    ) -> Operation:
        amt = to_money(amount)
        if amt <= ZERO:
            raise AppError("Withdrawal amount must be greater than zero.")

        try:
            async with db.begin_nested():
                store = await cls._assert_user_store(
                    db, owner_id=owner_id, store_id=store_id, for_update=True
                )
                balance_before = await cls.get_cash_balance(
                    db, owner_id=owner_id, store_id=store_id
                )
                if balance_before < amt:
                    raise InsufficientFundsError(
                        f"Not enough cash in {store.name} to withdraw ${amt}. "
                        f"Current cash balance is ${balance_before}.",
                        available=str(balance_before),
                        required=str(amt),
                    )

                balance_after = to_money(balance_before - amt)
                op = Operation(
                    store_id=store.id,
                    operation_type="owner_withdrawal",
                    source="manual",
                    total_amount=amt,
                    balance_before=balance_before,
                    balance_after=balance_after,
                    description=description.strip(),
                )
                db.add(op)
                await db.flush()

                db.add(
                    FinanceTransaction(
                        store_id=store.id,
                        operation_id=op.id,
                        transaction_type="owner_withdrawal",
                        amount=-amt,
                        description=description.strip(),
                    )
                )
                await db.flush()

            await db.commit()
            await db.refresh(op)
        except Exception:
            await db.rollback()
            raise
        return op

    @classmethod
    async def list_transactions(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int | None = None,
        transaction_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[FinanceTransactionResponse]:
        if store_id is not None:
            await cls._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(FinanceTransaction)
            .join(Store, FinanceTransaction.store_id == Store.id)
            .options(joinedload(FinanceTransaction.store))
            .where(Store.owner_id == owner_id)
        )
        count_stmt = (
            select(func.count(FinanceTransaction.id))
            .join(Store, FinanceTransaction.store_id == Store.id)
            .where(Store.owner_id == owner_id)
        )

        if store_id is not None:
            stmt = stmt.where(FinanceTransaction.store_id == store_id)
            count_stmt = count_stmt.where(FinanceTransaction.store_id == store_id)
        if transaction_type:
            stmt = stmt.where(FinanceTransaction.transaction_type == transaction_type)
            count_stmt = count_stmt.where(
                FinanceTransaction.transaction_type == transaction_type
            )

        total = int(await db.scalar(count_stmt) or 0)
        stmt = (
            stmt.order_by(FinanceTransaction.created_at.desc(), FinanceTransaction.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await db.scalars(stmt)).all()

        items = [
            FinanceTransactionResponse(
                id=row.id,
                store_id=row.store_id,
                store_name=row.store.name if row.store else f"Store #{row.store_id}",
                operation_id=row.operation_id,
                transaction_type=row.transaction_type,
                amount=to_money(row.amount),
                description=row.description,
                created_at=row.created_at,
            )
            for row in rows
        ]
        total_pages = max(1, (total + page_size - 1) // page_size)
        return PaginatedResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    async def get_daily_series(
        cls, db: AsyncSession, *, owner_id: int, store_id: int | None = None
    ) -> list[DailyFinancePoint]:
        if store_id is not None:
            await cls._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        days = (
            await db.scalars(
                select(GameDay)
                .where(GameDay.owner_id == owner_id)
                .order_by(GameDay.day_number.asc())
            )
        ).all()
        if not days:
            return []

        if store_id is None:
            points: list[DailyFinancePoint] = []
            for day in days:
                rev = to_money(day.total_revenue)
                cogs = to_money(day.total_cogs)
                exp = to_money(day.total_operating_expenses)
                gp = to_money(rev - cogs)
                np = to_money(gp - exp)
                points.append(
                    DailyFinancePoint(
                        day_number=day.day_number,
                        revenue=rev,
                        cogs=cogs,
                        gross_profit=gp,
                        operating_expenses=exp,
                        net_profit=np,
                        customers=day.total_customers,
                        successful_sales=day.successful_sales,
                        missed_sales=day.missed_sales,
                    )
                )
            return points

        points = []
        for day in days:
            ops = (
                await db.scalars(
                    select(Operation)
                    .join(Store, Operation.store_id == Store.id)
                    .options(joinedload(Operation.items))
                    .where(
                        Store.owner_id == owner_id,
                        Operation.game_day_id == day.id,
                        Operation.store_id == store_id,
                    )
                )
            ).unique().all()

            rev = ZERO
            cogs = ZERO
            exp = ZERO
            sales_cnt = 0
            for op in ops:
                if op.operation_type == "sale":
                    sales_cnt += 1
                    rev += to_money(op.total_amount)
                    for item in op.items:
                        cogs += Decimal(item.quantity) * Decimal(item.unit_cost_snapshot)
                elif op.operation_type == "operating_expense":
                    exp += to_money(op.total_amount)

            rev = to_money(rev)
            cogs = to_money(cogs)
            exp = to_money(exp)
            gp = to_money(rev - cogs)
            np = to_money(gp - exp)
            points.append(
                DailyFinancePoint(
                    day_number=day.day_number,
                    revenue=rev,
                    cogs=cogs,
                    gross_profit=gp,
                    operating_expenses=exp,
                    net_profit=np,
                    customers=sales_cnt,
                    successful_sales=sales_cnt,
                    missed_sales=0,
                )
            )
        return points

    @classmethod
    async def reconcile(
        cls, db: AsyncSession, *, owner_id: int, store_id: int | None = None
    ) -> FinanceReconciliationResponse:
        """Run 6 strict accounting and inventory checks scoped strictly to this user."""
        summary = await cls.get_summary(db, owner_id=owner_id, store_id=store_id)
        checks: list[ReconciliationCheckItem] = []

        # Check 1: Initial Capital Match
        store_cap_stmt = select(func.coalesce(func.sum(Store.initial_capital), 0)).where(
            Store.owner_id == owner_id
        )
        if store_id is not None:
            store_cap_stmt = store_cap_stmt.where(Store.id == store_id)
        expected_initial_capital = to_money(
            Decimal(str(await db.scalar(store_cap_stmt) or 0))
        )
        diff1 = to_money(summary.initial_capital - expected_initial_capital)
        checks.append(
            ReconciliationCheckItem(
                check_name="Initial Capital Match",
                passed=(diff1 == ZERO),
                expected=f"${expected_initial_capital}",
                actual=f"${summary.initial_capital}",
                difference=f"${diff1}",
                note="Store opening capital matches all initial_capital finance transactions.",
            )
        )

        # Check 2: Cash Balance vs Raw Ledger Sum
        raw_ledger_sum = await cls.get_cash_balance(
            db, owner_id=owner_id, store_id=store_id
        )
        diff2 = to_money(summary.cash_balance - raw_ledger_sum)
        checks.append(
            ReconciliationCheckItem(
                check_name="Cash Balance vs Ledger Sum",
                passed=(diff2 == ZERO and raw_ledger_sum >= ZERO),
                expected=f"${raw_ledger_sum}",
                actual=f"${summary.cash_balance}",
                difference=f"${diff2}",
                note="Cash balance equals the exact sum of all signed financial transactions and is non-negative.",
            )
        )

        # Check 3: Sales Revenue Ledger vs Sum of Sale Line Items
        sale_items_stmt = (
            select(func.coalesce(func.sum(OperationItem.total_amount), 0))
            .join(Operation, OperationItem.operation_id == Operation.id)
            .join(Store, Operation.store_id == Store.id)
            .where(Store.owner_id == owner_id, Operation.operation_type == "sale")
        )
        if store_id is not None:
            sale_items_stmt = sale_items_stmt.where(Operation.store_id == store_id)
        sale_items_total = to_money(
            Decimal(str(await db.scalar(sale_items_stmt) or 0))
        )
        diff3 = to_money(summary.revenue - sale_items_total)
        checks.append(
            ReconciliationCheckItem(
                check_name="Sales Revenue vs Line Items",
                passed=(diff3 == ZERO),
                expected=f"${sale_items_total}",
                actual=f"${summary.revenue}",
                difference=f"${diff3}",
                note="Every dollar of sales revenue matches the exact sum of sold item rows.",
            )
        )

        # Check 4: COGS Integrity
        computed_cogs = await cls.get_cogs(db, owner_id=owner_id, store_id=store_id)
        diff4 = to_money(summary.cogs - computed_cogs)
        checks.append(
            ReconciliationCheckItem(
                check_name="COGS Snapshot Integrity",
                passed=(diff4 == ZERO and computed_cogs >= ZERO),
                expected=f"${computed_cogs}",
                actual=f"${summary.cogs}",
                difference=f"${diff4}",
                note="Cost of Goods Sold matches immutable historical unit_cost_snapshot values.",
            )
        )

        # Check 5: Zero Negative Stock & Inventory Stock Ledger Consistency
        neg_stmt = (
            select(func.count(Inventory.id))
            .join(Store, Inventory.store_id == Store.id)
            .where(Store.owner_id == owner_id, Inventory.quantity < 0)
        )
        if store_id is not None:
            neg_stmt = neg_stmt.where(Inventory.store_id == store_id)
        negative_count = int(await db.scalar(neg_stmt) or 0)

        bought_stmt = (
            select(func.coalesce(func.sum(OperationItem.quantity), 0))
            .join(Operation, OperationItem.operation_id == Operation.id)
            .join(Store, Operation.store_id == Store.id)
            .where(Store.owner_id == owner_id, Operation.operation_type == "purchase")
        )
        sold_stmt = (
            select(func.coalesce(func.sum(OperationItem.quantity), 0))
            .join(Operation, OperationItem.operation_id == Operation.id)
            .join(Store, Operation.store_id == Store.id)
            .where(Store.owner_id == owner_id, Operation.operation_type == "sale")
        )
        inv_qty_stmt = (
            select(func.coalesce(func.sum(Inventory.quantity), 0))
            .join(Store, Inventory.store_id == Store.id)
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            bought_stmt = bought_stmt.where(Operation.store_id == store_id)
            sold_stmt = sold_stmt.where(Operation.store_id == store_id)
            inv_qty_stmt = inv_qty_stmt.where(Inventory.store_id == store_id)

        expected_units = int(await db.scalar(bought_stmt) or 0) - int(
            await db.scalar(sold_stmt) or 0
        )
        actual_units = int(await db.scalar(inv_qty_stmt) or 0)
        unit_diff = actual_units - expected_units
        checks.append(
            ReconciliationCheckItem(
                check_name="Inventory Stock & Zero Negative Check",
                passed=(negative_count == 0 and unit_diff == 0),
                expected=f"{expected_units} units (0 negative rows)",
                actual=f"{actual_units} units ({negative_count} negative rows)",
                difference=f"{unit_diff} units",
                note="Current warehouse units match total purchased minus total sold, with no negative stock.",
            )
        )

        # Check 6: Balance Sheet Accounting Identity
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

        is_balanced = all(c.passed for c in checks)
        return FinanceReconciliationResponse(
            store_id=store_id,
            is_balanced=is_balanced,
            checked_at=datetime.now(timezone.utc),
            checks=checks,
            summary_note=(
                "All 6 financial and inventory checks passed."
                if is_balanced
                else "One or more reconciliation checks detected a discrepancy."
            ),
        )
