"""PurchaseService: atomic supplier purchases with balance validation and weighted average cost."""

from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.decimal_utils import ZERO, to_money, to_unit_cost
from app.core.exceptions import AppError, InsufficientFundsError, NotFoundError
from app.models import (
    FinanceTransaction,
    Inventory,
    Operation,
    OperationItem,
    Product,
    Store,
    Supplier,
)
from app.schemas.operations import LineItemInput
from app.services.finance_service import FinanceService


class PurchaseService:
    """Executes atomic inventory purchases and updates cash ledger and weighted average costs."""

    @classmethod
    def execute_purchase(
        cls,
        db: Session,
        *,
        store_id: int,
        items: list[LineItemInput],
        supplier_id: int | None = None,
        description: str | None = None,
        source: str = "manual",
        game_day_id: int | None = None,
        commit: bool = True,
    ) -> Operation:
        if not items:
            raise AppError("A purchase must include at least one product.")

        store = db.get(Store, store_id)
        if store is None:
            raise NotFoundError(f"Store #{store_id} was not found.")
        if store.status != "active":
            raise AppError(f"Store '{store.name}' is inactive and cannot receive purchases.")

        if supplier_id is not None and db.get(Supplier, supplier_id) is None:
            raise NotFoundError(f"Supplier #{supplier_id} was not found.")

        # Validate every product and compute total cost before modifying any database state
        prepared_lines: list[tuple[Product, int, Decimal, Decimal]] = []
        total_cost = ZERO
        resolved_supplier_id = supplier_id

        for line in items:
            if line.quantity <= 0:
                raise AppError("Purchase quantity must be greater than zero.")

            product = db.get(Product, line.product_id)
            if product is None:
                raise NotFoundError(f"Product #{line.product_id} was not found.")
            if not product.is_active:
                raise AppError(f"Product '{product.name}' is archived and cannot be purchased.")

            unit_price = (
                to_money(line.unit_price)
                if line.unit_price is not None
                else to_money(product.base_purchase_price)
            )
            if unit_price <= ZERO:
                raise AppError(f"Purchase price for '{product.name}' must be positive.")

            line_total = to_money(unit_price * line.quantity)
            total_cost = to_money(total_cost + line_total)
            prepared_lines.append((product, line.quantity, unit_price, line_total))

            if resolved_supplier_id is None and product.supplier_id is not None:
                resolved_supplier_id = product.supplier_id

        balance_before = FinanceService.get_cash_balance(db, store_id)
        if balance_before < total_cost:
            raise InsufficientFundsError(
                f"Not enough cash in {store.name} to complete this purchase. "
                f"Available balance: ${balance_before}, order cost: ${total_cost}.",
                available=str(balance_before),
                required=str(total_cost),
            )

        balance_after = to_money(balance_before - total_cost)
        desc = (
            description.strip()
            if description and description.strip()
            else f"Supplier delivery ({len(prepared_lines)} item line(s)) for {store.name}"
        )

        try:
            with db.begin_nested():
                op = Operation(
                    store_id=store.id,
                    game_day_id=game_day_id,
                    supplier_id=resolved_supplier_id,
                    operation_type="purchase",
                    source=source,
                    total_amount=total_cost,
                    balance_before=balance_before,
                    balance_after=balance_after,
                    description=desc,
                )
                db.add(op)
                db.flush()

                for product, qty, unit_price, line_total in prepared_lines:
                    inv = db.scalar(
                        select(Inventory).where(
                            Inventory.store_id == store.id,
                            Inventory.product_id == product.id,
                        )
                    )
                    if inv is None:
                        inv = Inventory(
                            store_id=store.id,
                            product_id=product.id,
                            quantity=0,
                            avg_unit_cost=Decimal("0.0000"),
                        )
                        db.add(inv)
                        db.flush()

                    stock_before = inv.quantity
                    stock_after = stock_before + qty

                    # Weighted average inventory cost update
                    prev_value = Decimal(stock_before) * Decimal(inv.avg_unit_cost)
                    new_value = prev_value + (Decimal(qty) * unit_price)
                    inv.quantity = stock_after
                    inv.avg_unit_cost = to_unit_cost(new_value / Decimal(stock_after))

                    db.add(
                        OperationItem(
                            operation_id=op.id,
                            product_id=product.id,
                            quantity=qty,
                            unit_price=unit_price,
                            unit_cost_snapshot=to_unit_cost(unit_price),
                            total_amount=line_total,
                            stock_before=stock_before,
                            stock_after=stock_after,
                        )
                    )

                db.add(
                    FinanceTransaction(
                        store_id=store.id,
                        operation_id=op.id,
                        transaction_type="purchase_payment",
                        amount=-total_cost,
                        description=desc,
                    )
                )
                db.flush()

            if commit:
                db.commit()
        except Exception:
            if commit:
                db.rollback()
            raise

        return db.scalar(
            select(Operation)
            .options(
                joinedload(Operation.store),
                joinedload(Operation.supplier),
                joinedload(Operation.game_day),
                joinedload(Operation.items).joinedload(OperationItem.product),
            )
            .where(Operation.id == op.id)
        )
