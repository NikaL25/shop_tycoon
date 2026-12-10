"""Async idempotent catalog seeding and per-user atomic business bootstrap."""

from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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

STARTER_META_BY_SKU = {
    row[0]: (row[8], row[9]) for row in STARTER_PRODUCTS
}


async def ensure_global_catalog(db: AsyncSession, *, commit: bool = False) -> list[Product]:
    """Ensure the shared starter suppliers and global catalog products (owner_id IS NULL) exist."""
    existing_suppliers = (
        await db.scalars(select(Supplier).order_by(Supplier.id.asc()))
    ).all()
    suppliers_by_name = {s.name: s for s in existing_suppliers}
    ordered_suppliers: list[Supplier] = []

    for item in STARTER_SUPPLIERS:
        sup = suppliers_by_name.get(item["name"])
        if sup is None:
            sup = Supplier(**item)
            db.add(sup)
            await db.flush()
            suppliers_by_name[sup.name] = sup
        ordered_suppliers.append(sup)

    existing_products = (
        await db.scalars(
            select(Product)
            .where(Product.owner_id.is_(None))
            .order_by(Product.id.asc())
        )
    ).all()
    products_by_sku = {p.sku: p for p in existing_products}
    global_products: list[Product] = []

    for (
        sku,
        name,
        desc,
        category,
        icon,
        sup_idx,
        buy_price,
        sell_price,
        _base_demand,
        _starter_qty,
    ) in STARTER_PRODUCTS:
        prod = products_by_sku.get(sku)
        if prod is None:
            prod = Product(
                owner_id=None,
                sku=sku,
                name=name,
                description=desc,
                category=category,
                icon=icon,
                supplier_id=ordered_suppliers[sup_idx].id,
                base_purchase_price=to_money(buy_price),
                base_selling_price=to_money(sell_price),
                is_active=True,
            )
            db.add(prod)
            await db.flush()
            products_by_sku[sku] = prod
        global_products.append(prod)

    if commit:
        await db.commit()
    return global_products


async def seed_user_business(
    db: AsyncSession,
    *,
    owner_id: int,
    initial_capital: Decimal = Decimal("1500.00"),
    commit: bool = True,
) -> Store:
    """Atomically create a newly registered user's isolated BusinessState and starter Street Stall."""
    existing_store = await db.scalar(
        select(Store)
        .where(Store.owner_id == owner_id)
        .order_by(Store.id.asc())
        .limit(1)
    )
    if existing_store is not None:
        existing_state = await db.scalar(
            select(BusinessState).where(BusinessState.owner_id == owner_id)
        )
        if existing_state is None:
            db.add(BusinessState(owner_id=owner_id, stage="kiosk", current_day=0))
            if commit:
                await db.commit()
            else:
                await db.flush()
        return existing_store

    global_products = await ensure_global_catalog(db, commit=False)
    first_supplier = await db.scalar(select(Supplier).order_by(Supplier.id.asc()).limit(1))

    state = await db.scalar(
        select(BusinessState).where(BusinessState.owner_id == owner_id)
    )
    if state is None:
        state = BusinessState(owner_id=owner_id, stage="kiosk", current_day=0)
        db.add(state)

    cap = to_money(initial_capital)
    store = Store(
        owner_id=owner_id,
        name="Sunrise Corner Stall",
        store_type="kiosk",
        level=1,
        status="active",
        initial_capital=cap,
        daily_operating_cost=Decimal("15.00"),
    )
    db.add(store)
    await db.flush()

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
    await db.flush()

    db.add(
        FinanceTransaction(
            store_id=store.id,
            operation_id=cap_op.id,
            transaction_type="initial_capital",
            amount=cap,
            description="Initial business capital",
        )
    )

    starter_items_spec: list[tuple[Product, Inventory, int]] = []
    starter_total = Decimal("0.00")

    for product in global_products:
        base_demand, starter_qty = STARTER_META_BY_SKU.get(
            product.sku, (Decimal("4.00"), 0)
        )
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

    await db.flush()

    if starter_items_spec and starter_total <= cap:
        balance_after = to_money(cap - starter_total)
        purchase_op = Operation(
            store_id=store.id,
            supplier_id=first_supplier.id if first_supplier else None,
            operation_type="purchase",
            source="system",
            total_amount=starter_total,
            balance_before=cap,
            balance_after=balance_after,
            description="Starter inventory delivery to stock Sunrise Corner Stall shelves.",
        )
        db.add(purchase_op)
        await db.flush()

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

    if commit:
        await db.commit()
        await db.refresh(store)
    else:
        await db.flush()
    return store
