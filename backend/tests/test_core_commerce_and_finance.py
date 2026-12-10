"""Async tests for purchases, sales, atomicity, finance accounting, withdrawals, and filtering."""

from decimal import Decimal
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.database.seed import ensure_global_catalog, seed_user_business
from app.models import Inventory, Operation, Product, Store, User
from app.schemas.operations import LineItemInput
from app.services.sales_service import SalesService
from tests.conftest import truncate_all_tables


async def test_purchase_and_sale_update_stock_balance_and_reconcile(client: httpx.AsyncClient):
    stores = (await client.get("/api/v1/stores")).json()
    store_id = stores[0]["id"]
    initial_cash = Decimal(stores[0]["cash_balance"])

    products = (await client.get("/api/v1/products")).json()["items"]
    coffee = next(p for p in products if p["name"] == "Artisan Coffee")
    chips = next(p for p in products if p["name"] == "Crispy Potato Chips")

    # 1. Multi-item purchase
    purchase_resp = await client.post(
        "/api/v1/purchases",
        json={
            "store_id": store_id,
            "items": [
                {"product_id": coffee["id"], "quantity": 10},
                {"product_id": chips["id"], "quantity": 20},
            ],
            "description": "Restock coffee and chips",
        },
    )
    assert purchase_resp.status_code == 201
    purchase = purchase_resp.json()
    expected_cost = Decimal("1.80") * 10 + Decimal("0.90") * 20  # $36.00
    assert Decimal(purchase["total_amount"]) == expected_cost
    assert Decimal(purchase["balance_after"]) == initial_cash - expected_cost
    assert len(purchase["items"]) == 2

    # Accounting check: purchase alone does NOT decrease net profit
    summary_after_buy = (
        await client.get(f"/api/v1/finance/summary?store_id={store_id}")
    ).json()
    assert Decimal(summary_after_buy["net_profit"]) == Decimal("0.00")
    assert Decimal(summary_after_buy["cash_balance"]) == initial_cash - expected_cost

    # 2. Create a custom product, purchase and sell it, then change its price — past COGS/revenue MUST NOT change
    suppliers = (await client.get("/api/v1/suppliers")).json()
    custom_prod_resp = await client.post(
        "/api/v1/products",
        json={
            "sku": "BEV-888",
            "name": "Cold Brew Special",
            "description": "Owner custom cold brew.",
            "category": "Beverages",
            "icon": "coffee",
            "supplier_id": suppliers[0]["id"],
            "base_purchase_price": "2.00",
            "base_selling_price": "5.00",
            "base_demand": "4.00",
        },
    )
    assert custom_prod_resp.status_code == 201
    custom_prod = custom_prod_resp.json()

    await client.post(
        "/api/v1/purchases",
        json={"store_id": store_id, "items": [{"product_id": custom_prod["id"], "quantity": 10}]},
    )

    sale_resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [
                {"product_id": custom_prod["id"], "quantity": 4},
                {"product_id": chips["id"], "quantity": 5},
            ],
        },
    )
    assert sale_resp.status_code == 201
    sale = sale_resp.json()
    expected_rev = Decimal("5.00") * 4 + Decimal("2.40") * 5  # 20.00 + 12.00 = 32.00
    expected_cogs = Decimal("2.00") * 4 + Decimal("0.90") * 5  # 8.00 + 4.50 = 12.50
    assert Decimal(sale["total_amount"]) == expected_rev

    # 3. Change custom product price AFTER sale — past COGS and revenue MUST NOT change
    patch_resp = await client.patch(
        f"/api/v1/products/{custom_prod['id']}",
        json={"base_purchase_price": "3.50", "base_selling_price": "8.00"},
    )
    assert patch_resp.status_code == 200

    # Shared starter catalog products remain read-only per user (403/404)
    shared_patch = await client.patch(
        f"/api/v1/products/{coffee['id']}",
        json={"base_selling_price": "9.99"},
    )
    assert shared_patch.status_code in (403, 404)

    summary_after_sale = (
        await client.get(f"/api/v1/finance/summary?store_id={store_id}")
    ).json()
    assert Decimal(summary_after_sale["revenue"]) == expected_rev
    assert Decimal(summary_after_sale["cogs"]) == expected_cogs
    assert Decimal(summary_after_sale["gross_profit"]) == expected_rev - expected_cogs
    assert Decimal(summary_after_sale["net_profit"]) == expected_rev - expected_cogs

    # 4. Full financial reconciliation passes
    recon = (await client.get(f"/api/v1/finance/reconcile?store_id={store_id}")).json()
    assert recon["is_balanced"] is True
    assert all(check["passed"] for check in recon["checks"])


async def test_purchase_insufficient_funds_rolls_back(client: httpx.AsyncClient):
    store = (await client.get("/api/v1/stores")).json()[0]
    coffee = next(
        p for p in (await client.get("/api/v1/products")).json()["items"] if p["name"] == "Artisan Coffee"
    )
    inv_before = (
        await client.get(f"/api/v1/inventory?store_id={store['id']}&search=Coffee")
    ).json()["items"][0]["quantity"]
    ops_before = (await client.get("/api/v1/operations")).json()["total"]

    # Attempt to order 5000 coffees ($9,000 > ~$1,400 balance)
    resp = await client.post(
        "/api/v1/purchases",
        json={
            "store_id": store["id"],
            "items": [{"product_id": coffee["id"], "quantity": 5000}],
        },
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INSUFFICIENT_FUNDS"

    store_after = (await client.get(f"/api/v1/stores/{store['id']}")).json()
    inv_after = (
        await client.get(f"/api/v1/inventory?store_id={store['id']}&search=Coffee")
    ).json()["items"][0]["quantity"]
    ops_after = (await client.get("/api/v1/operations")).json()["total"]

    assert store_after["cash_balance"] == store["cash_balance"]
    assert inv_after == inv_before
    assert ops_after == ops_before


async def test_sale_atomicity_prevents_partial_execution(client: httpx.AsyncClient):
    store = (await client.get("/api/v1/stores")).json()[0]
    products = (await client.get("/api/v1/products")).json()["items"]
    coffee = next(p for p in products if p["name"] == "Artisan Coffee")
    apples = next(p for p in products if p["name"] == "Red Apples Pack")  # seeded at 0 stock

    inv_coffee_before = (
        await client.get(f"/api/v1/inventory?store_id={store['id']}&search=Coffee")
    ).json()["items"][0]["quantity"]
    assert inv_coffee_before > 2

    # Item 1 (Coffee) IS in stock, Item 2 (Apples) has 0 stock -> ENTIRE sale must abort with 409 Conflict
    resp = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store["id"],
            "items": [
                {"product_id": coffee["id"], "quantity": 2},
                {"product_id": apples["id"], "quantity": 1},
            ],
        },
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    inv_coffee_after = (
        await client.get(f"/api/v1/inventory?store_id={store['id']}&search=Coffee")
    ).json()["items"][0]["quantity"]
    store_after = (await client.get(f"/api/v1/stores/{store['id']}")).json()
    assert inv_coffee_after == inv_coffee_before
    assert store_after["cash_balance"] == store["cash_balance"]


async def test_owner_withdrawal_separate_from_profit_and_reconciles(client: httpx.AsyncClient):
    store = (await client.get("/api/v1/stores")).json()[0]
    store_id = store["id"]
    coffee = next(
        p for p in (await client.get("/api/v1/products")).json()["items"] if p["name"] == "Artisan Coffee"
    )

    await client.post(
        "/api/v1/sales",
        json={"store_id": store_id, "items": [{"product_id": coffee["id"], "quantity": 5}]},
    )
    before = (await client.get(f"/api/v1/finance/summary?store_id={store_id}")).json()

    w_resp = await client.post(
        "/api/v1/finance/withdrawals",
        json={"store_id": store_id, "amount": "200.00", "description": "Owner monthly payout"},
    )
    assert w_resp.status_code == 201

    after = (await client.get(f"/api/v1/finance/summary?store_id={store_id}")).json()
    assert Decimal(after["cash_balance"]) == Decimal(before["cash_balance"]) - Decimal("200.00")
    assert Decimal(after["owner_withdrawals"]) == Decimal("200.00")
    assert Decimal(after["net_profit"]) == Decimal(before["net_profit"])

    too_much = await client.post(
        "/api/v1/finance/withdrawals",
        json={"store_id": store_id, "amount": "99999.00", "description": "Too much"},
    )
    assert too_much.status_code == 400
    assert too_much.json()["error"]["code"] == "INSUFFICIENT_FUNDS"

    recon = (await client.get(f"/api/v1/finance/reconcile?store_id={store_id}")).json()
    assert recon["is_balanced"] is True


async def test_search_filter_sort_and_pagination(client: httpx.AsyncClient):
    bev = (
        await client.get("/api/v1/products?category=Beverages&sort_by=selling_price&sort_dir=desc")
    ).json()
    assert bev["total"] == 3
    prices = [Decimal(p["base_selling_price"]) for p in bev["items"]]
    assert prices == sorted(prices, reverse=True)

    out = (await client.get("/api/v1/inventory?stock_status=out")).json()
    assert out["total"] >= 2
    assert all(item["quantity"] == 0 for item in out["items"])

    ops = (await client.get("/api/v1/operations?operation_type=purchase&page=1&page_size=1")).json()
    assert len(ops["items"]) == 1
    assert ops["items"][0]["operation_type"] == "purchase"


async def test_data_persistence_across_restart(test_db_url: str, pg_engine: AsyncEngine):
    await truncate_all_tables(pg_engine)

    # Engine 1: seed user & execute a sale, then dispose engine (simulating server shutdown)
    eng1 = create_async_engine(test_db_url, future=True, poolclass=NullPool)
    S1 = async_sessionmaker(bind=eng1, class_=AsyncSession, expire_on_commit=False)
    async with S1() as db1:
        await ensure_global_catalog(db1, commit=True)
        user = User(email="persist@shoptycoon.app", hashed_password="hashed-placeholder")
        db1.add(user)
        await db1.flush()
        store = await seed_user_business(db1, owner_id=user.id, commit=True)
        coffee = await db1.scalar(select(Product).where(Product.name == "Artisan Coffee"))
        await SalesService.execute_sale(
            db1,
            owner_id=user.id,
            store_id=store.id,
            items=[LineItemInput(product_id=coffee.id, quantity=3)],
        )
    await eng1.dispose()

    # Engine 2 (simulating full app restart): new async PostgreSQL connection reads persisted rows
    eng2 = create_async_engine(test_db_url, future=True, poolclass=NullPool)
    S2 = async_sessionmaker(bind=eng2, class_=AsyncSession, expire_on_commit=False)
    async with S2() as db2:
        stores = (await db2.scalars(select(Store))).all()
        assert len(stores) == 1
        coffee = await db2.scalar(select(Product).where(Product.name == "Artisan Coffee"))
        inv = await db2.scalar(
            select(Inventory).where(
                Inventory.store_id == stores[0].id, Inventory.product_id == coffee.id
            )
        )
        assert inv is not None
        assert inv.quantity == 11  # 14 starter - 3 sold
        sales = (await db2.scalars(select(Operation).where(Operation.operation_type == "sale"))).all()
        assert len(sales) == 1
    await eng2.dispose()


def test_postgres_url_validation_and_neon_ssl():
    from app.core.config import mask_database_url, normalize_postgres_url

    with pytest.raises(ValueError, match="PostgreSQL, not SQLite"):
        normalize_postgres_url("sqlite:///./shop_tycoon.db")

    neon_raw = "postgresql://neondb_owner:secret123@ep-cool-river-12345-pooler.us-east-2.aws.neon.tech/neondb"
    normalized = normalize_postgres_url(neon_raw)
    assert normalized.startswith("postgresql+psycopg://")
    assert "sslmode=require" in normalized

    masked = mask_database_url(normalized)
    assert "secret123" not in masked
    assert "***" in masked


async def test_operating_expense_reduces_net_profit_and_cash(client: httpx.AsyncClient):
    store = (await client.get("/api/v1/stores")).json()[0]
    before = (await client.get(f"/api/v1/finance/summary?store_id={store['id']}")).json()

    resp = await client.post(
        "/api/v1/finance/expenses",
        json={
            "store_id": store["id"],
            "amount": "45.50",
            "description": "Local flyer promotion",
        },
    )
    assert resp.status_code == 201
    after = (await client.get(f"/api/v1/finance/summary?store_id={store['id']}")).json()
    assert Decimal(after["cash_balance"]) == Decimal(before["cash_balance"]) - Decimal("45.50")
    assert Decimal(after["operating_expenses"]) == Decimal("45.50")
    assert Decimal(after["net_profit"]) == Decimal(before["net_profit"]) - Decimal("45.50")
    assert (await client.get(f"/api/v1/finance/reconcile?store_id={store['id']}")).json()["is_balanced"] is True


async def test_create_product_initializes_inventory_and_demand(client: httpx.AsyncClient):
    suppliers = (await client.get("/api/v1/suppliers")).json()
    resp = await client.post(
        "/api/v1/products",
        json={
            "sku": "BEV-099",
            "name": "Iced Matcha Latte",
            "description": "Refreshing green tea latte.",
            "category": "Beverages",
            "icon": "coffee",
            "supplier_id": suppliers[0]["id"],
            "base_purchase_price": "2.10",
            "base_selling_price": "5.40",
            "base_demand": "3.80",
        },
    )
    assert resp.status_code == 201
    created = resp.json()

    inv = (await client.get("/api/v1/inventory?search=Matcha")).json()
    assert inv["total"] == 1
    assert inv["items"][0]["quantity"] == 0

    profiles = (await client.get("/api/v1/demand/profiles")).json()
    assert any(p["product_id"] == created["id"] for p in profiles)
