"""Idempotent database seeding for initial Shop Tycoon game state."""

from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.decimal_utils import to_demand, to_money, to_unit_cost
from app.models import (
    BusinessState,
    DemandProfile,
    FinanceTransaction,
    Inventory,
    Operation,
    OperationItem,
    Product,
    Store,
    Supplier,
)


STARTER_SUPPLIERS = [
    {
        "name": "FreshRoast Supply",
        "category_focus": "Beverages",
        "reliability_note": "Same-day coffee, juice, and chilled drink deliveries.",
    },
    {
        "name": "City Bakery Co.",
        "category_focus": "Bakery",
        "reliability_note": "Warm morning pastries and artisan breads.",
    },
    {
        "name": "GreenMarket Wholesale",
        "category_focus": "Fresh Produce & Snacks",
        "reliability_note": "Bulk fruits, dairy essentials, and popular snacks.",
    },
]

# (sku, name, description, category, icon, supplier_idx, buy, sell, base_demand, starter_qty)
STARTER_PRODUCTS = [
    (
        "BEV-001",
        "Artisan Coffee",
        "Freshly roasted hot coffee cup for morning commuters.",
        "Beverages",
        "coffee",
        0,
        Decimal("1.80"),
        Decimal("4.50"),
        Decimal("6.50"),
        14,
    ),
    (
        "BEV-002",
        "Orange Juice",
        "Cold-pressed sweet orange juice in a 330ml bottle.",
        "Beverages",
        "citrus",
        0,
        Decimal("1.40"),
        Decimal("3.40"),
        Decimal("4.80"),
        10,
    ),
    (
        "BEV-003",
        "Sparkling Water",
        "Crisp chilled mineral water with light bubbles.",
        "Beverages",
        "droplets",
        0,
        Decimal("0.65"),
        Decimal("1.80"),
        Decimal("7.00"),
        18,
    ),
    (
        "BAK-001",
        "Butter Croissant",
        "Flaky golden pastry baked every morning.",
        "Bakery",
        "croissant",
        1,
        Decimal("1.10"),
        Decimal("2.90"),
        Decimal("5.50"),
        12,
    ),
    (
        "BAK-002",
        "Sourdough Bread",
        "Crusty country loaf made with slow fermentation.",
        "Bakery",
        "wheat",
        1,
        Decimal("1.90"),
        Decimal("4.60"),
        Decimal("3.20"),
        6,
    ),
    (
        "BAK-003",
        "Chocolate Muffin",
        "Soft dark chocolate muffin that pairs great with coffee.",
        "Bakery",
        "cake",
        1,
        Decimal("1.00"),
        Decimal("2.70"),
        Decimal("4.50"),
        10,
    ),
    (
        "SNK-001",
        "Roasted Almonds",
        "Lightly salted crunchy almond snack pack.",
        "Snacks",
        "cookie",
        2,
        Decimal("2.20"),
        Decimal("5.20"),
        Decimal("2.60"),
        5,
    ),
    (
        "SNK-002",
        "Crispy Potato Chips",
        "Classic sea-salt kettle chips.",
        "Snacks",
        "flame",
        2,
        Decimal("0.90"),
        Decimal("2.40"),
        Decimal("5.00"),
        0,
    ),
    (
        "PRD-001",
        "Red Apples Pack",
        "Sweet local red apples packed for easy grab-and-go.",
        "Fresh Produce",
        "apple",
        2,
        Decimal("1.60"),
        Decimal("3.90"),
        Decimal("3.50"),
        0,
    ),
    (
        "DAI-001",
        "Fresh Whole Milk",
        "Farm-fresh 1L bottle of whole milk.",
        "Dairy",
        "milk",
        2,
        Decimal("1.30"),
        Decimal("3.20"),
        Decimal("4.00"),
        8,
    ),
]


def seed_initial_data(db: Session, initial_capital: Decimal = Decimal("1500.00")) -> Store:
    """Populate initial game state if the database is empty. Safe to call repeatedly."""
    existing_store = db.scalar(select(Store).order_by(Store.id.asc()).limit(1))
    if existing_store is not None:
        # Ensure BusinessState exists
        if db.get(BusinessState, 1) is None:
            db.add(BusinessState(id=1, stage="kiosk", current_day=0))
            db.commit()
        return existing_store

    state = BusinessState(id=1, stage="kiosk", current_day=0)
    db.add(state)

    suppliers: list[Supplier] = []
    for item in STARTER_SUPPLIERS:
        supplier = Supplier(**item)
        db.add(supplier)
        suppliers.append(supplier)
    db.flush()

    products: list[tuple[Product, Decimal, int]] = []
    for (
        sku,
        name,
        desc,
        category,
        icon,
        sup_idx,
        buy_price,
        sell_price,
        base_demand,
        starter_qty,
    ) in STARTER_PRODUCTS:
        product = Product(
            sku=sku,
            name=name,
            description=desc,
            category=category,
            icon=icon,
            supplier_id=suppliers[sup_idx].id,
            base_purchase_price=to_money(buy_price),
            base_selling_price=to_money(sell_price),
            is_active=True,
        )
        db.add(product)
        products.append((product, base_demand, starter_qty))
    db.flush()

    cap = to_money(initial_capital)
    store = Store(
        name="Sunrise Corner Stall",
        store_type="kiosk",
        level=1,
        status="active",
        initial_capital=cap,
        daily_operating_cost=Decimal("15.00"),
    )
    db.add(store)
    db.flush()

    # Record initial capital operation + finance transaction
    cap_op = Operation(
        store_id=store.id,
        operation_type="initial_capital",
        source="system",
        total_amount=cap,
        balance_before=Decimal("0.00"),
        balance_after=cap,
        description="Opening business capital deposited for Sunrise Corner Stall.",
    )
    db.add(cap_op)
    db.flush()

    db.add(
        FinanceTransaction(
            store_id=store.id,
            operation_id=cap_op.id,
            transaction_type="initial_capital",
            amount=cap,
            description="Initial business capital",
        )
    )

    # Create inventory + demand profiles for all products, and record starter delivery properly
    starter_items_spec: list[tuple[Product, Inventory, int]] = []
    starter_total = Decimal("0.00")

    for product, base_demand, starter_qty in products:
        inv = Inventory(
            store_id=store.id,
            product_id=product.id,
            quantity=0,
            avg_unit_cost=Decimal("0.0000"),
        )
        db.add(inv)
        db.add(
            DemandProfile(
                store_id=store.id,
                product_id=product.id,
                base_demand=to_demand(base_demand),
                current_demand=to_demand(base_demand),
                adaptation_factor=Decimal("0.30"),
                min_demand=Decimal("0.50"),
                max_demand=Decimal("40.00"),
                last_adapted_day=0,
            )
        )
        if starter_qty > 0:
            line_total = to_money(product.base_purchase_price * starter_qty)
            starter_total += line_total
            starter_items_spec.append((product, inv, starter_qty))
    db.flush()

    if starter_items_spec and starter_total <= cap:
        balance_after = to_money(cap - starter_total)
        purchase_op = Operation(
            store_id=store.id,
            supplier_id=suppliers[0].id,
            operation_type="purchase",
            source="system",
            total_amount=starter_total,
            balance_before=cap,
            balance_after=balance_after,
            description="Starter inventory delivery to stock Sunrise Corner Stall shelves.",
        )
        db.add(purchase_op)
        db.flush()

        for product, inv, qty in starter_items_spec:
            unit_price = to_money(product.base_purchase_price)
            unit_cost = to_unit_cost(unit_price)
            line_total = to_money(unit_price * qty)
            inv.quantity = qty
            inv.avg_unit_cost = unit_cost
            db.add(
                OperationItem(
                    operation_id=purchase_op.id,
                    product_id=product.id,
                    quantity=qty,
                    unit_price=unit_price,
                    unit_cost_snapshot=unit_cost,
                    total_amount=line_total,
                    stock_before=0,
                    stock_after=qty,
                )
            )

        db.add(
            FinanceTransaction(
                store_id=store.id,
                operation_id=purchase_op.id,
                transaction_type="purchase_payment",
                amount=-starter_total,
                description="Starter stock delivery payment",
            )
        )

    db.commit()
    db.refresh(store)
    return store
