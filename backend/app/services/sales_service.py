"""SalesService: atomic multi-item sales with strict stock checks and COGS snapshots."""

from collections import defaultdict
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.decimal_utils import ZERO, to_money, to_unit_cost
from app.core.exceptions import AppError, InsufficientStockError, NotFoundError
from app.models import (
    FinanceTransaction,
    Inventory,
    Operation,
    OperationItem,
    Product,
    Store,
)
from app.schemas.operations import LineItemInput
from app.services.finance_service import FinanceService


class SalesService:
    """Executes atomic customer sales; aborts completely if any item lacks stock."""

    @classmethod
    def execute_sale(
        cls,
        db: Session,
        *,
        store_id: int,
        items: list[LineItemInput],
        description: str | None = None,
        source: str = "manual",
        game_day_id: int | None = None,
        commit: bool = True,
    ) -> Operation:
        if not items:
            raise AppError("A sale must include at least one product.")

        store = db.get(Store, store_id)
        if store is None:
            raise NotFoundError(f"Store #{store_id} was not found.")
        if store.status != "active":
            raise AppError(f"Store '{store.name}' is inactive and cannot process sales.")

        # Phase 1: Validate ALL products and aggregate requested stock BEFORE any mutation
        requested_by_product: dict[int, int] = defaultdict(int)
        products_map: dict[int, Product] = {}
        prepared_lines: list[tuple[Product, int, Decimal, Decimal]] = []
        total_revenue = ZERO

        for line in items:
            if line.quantity <= 0:
                raise AppError("Sale quantity must be greater than zero.")

            product = products_map.get(line.product_id) or db.get(Product, line.product_id)
            if product is None:
                raise NotFoundError(f"Product #{line.product_id} was not found.")
            if not product.is_active:
                raise AppError(f"Product '{product.name}' is not active for sale.")
            products_map[product.id] = product

            unit_price = (
                to_money(line.unit_price)
                if line.unit_price is not None
                else to_money(product.base_selling_price)
            )
            if unit_price <= ZERO:
                raise AppError(f"Selling price for '{product.name}' must be positive.")

            line_total = to_money(unit_price * line.quantity)
            total_revenue = to_money(total_revenue + line_total)
            requested_by_product[product.id] += line.quantity
            prepared_lines.append((product, line.quantity, unit_price, line_total))

        # Check stock availability for every product in the sale
        inventories_map: dict[int, Inventory] = {}
        for product_id, needed_qty in requested_by_product.items():
            inv = db.scalar(
                select(Inventory).where(
                    Inventory.store_id == store.id,
                    Inventory.product_id == product_id,
                )
            )
            available = inv.quantity if inv is not None else 0
            if available < needed_qty:
                prod_name = products_map[product_id].name
                raise InsufficientStockError(
                    f"Not enough stock of '{prod_name}' in {store.name}. "
                    f"Available: {available}, requested: {needed_qty}. Sale cancelled.",
                    product_name=prod_name,
                    available=available,
                    requested=needed_qty,
                )
            assert inv is not None
            inventories_map[product_id] = inv

        balance_before = FinanceService.get_cash_balance(db, store.id)
        balance_after = to_money(balance_before + total_revenue)
        desc = (
            description.strip()
            if description and description.strip()
            else f"Customer sale ({len(prepared_lines)} item line(s)) at {store.name}"
        )

        # Phase 2: Perform all database writes inside a single atomic savepoint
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

                for product, qty, unit_price, line_total in prepared_lines:
                    inv = inventories_map[product.id]
                    stock_before = inv.quantity
                    stock_after = stock_before - qty
                    if stock_after < 0:
                        raise InsufficientStockError(
                            f"Not enough stock of '{product.name}'.",
                            product_name=product.name,
                            available=stock_before,
                            requested=qty,
                        )

                    # Snapshot unit cost at time of sale so future price changes never mutate history
                    cost_snapshot = (
                        to_unit_cost(inv.avg_unit_cost)
                        if Decimal(inv.avg_unit_cost) > ZERO
                        else to_unit_cost(product.base_purchase_price)
                    )

                    inv.quantity = stock_after
                    if stock_after == 0:
                        inv.avg_unit_cost = Decimal("0.0000")

                    db.add(
                        OperationItem(
                            operation_id=op.id,
                            product_id=product.id,
                            quantity=qty,
                            unit_price=unit_price,
                            unit_cost_snapshot=cost_snapshot,
                            total_amount=line_total,
                            stock_before=stock_before,
                            stock_after=stock_after,
                        )
                    )

                db.add(
                    FinanceTransaction(
                        store_id=store.id,
                        operation_id=op.id,
                        transaction_type="sale_income",
                        amount=total_revenue,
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
