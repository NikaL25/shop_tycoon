"""Async tests for simulation, seed reproducibility, automation, demand adaptation, progression, and multi-store."""

from decimal import Decimal
import httpx
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.database.seed import ensure_global_catalog, seed_user_business
from app.models import User
from app.services.finance_service import FinanceService
from app.services.simulation_service import SimulationService
from tests.conftest import truncate_all_tables


async def test_simulation_is_reproducible_with_same_seed(pg_engine: AsyncEngine):
    async def run_isolated(seed: int):
        await truncate_all_tables(pg_engine)
        factory = async_sessionmaker(bind=pg_engine, class_=AsyncSession, expire_on_commit=False)
        async with factory() as db:
            await ensure_global_catalog(db, commit=True)
            user = User(email="sim@shoptycoon.app", hashed_password="hashed-placeholder")
            db.add(user)
            await db.flush()
            await seed_user_business(db, owner_id=user.id, commit=True)

            sim = await SimulationService.run_days(
                db, owner_id=user.id, days=3, seed=seed, run_automation_daily=False
            )
            summary = await FinanceService.get_summary(db, owner_id=user.id)
            recon = await FinanceService.reconcile(db, owner_id=user.id)
            assert recon.is_balanced is True
        return sim, summary

    sim_a, sum_a = await run_isolated(seed=4242)
    sim_b, sum_b = await run_isolated(seed=4242)

    assert sim_a.total_customers == sim_b.total_customers
    assert sim_a.total_successful_sales == sim_b.total_successful_sales
    assert sim_a.total_missed_sales == sim_b.total_missed_sales
    assert sim_a.total_revenue == sim_b.total_revenue
    assert sum_a.cash_balance == sum_b.cash_balance
    assert sum_a.net_profit == sum_b.net_profit


async def test_automation_executes_via_purchase_service_and_logs_failures(client: httpx.AsyncClient):
    store = (await client.get("/api/v1/stores")).json()[0]
    store_id = store["id"]
    products = (await client.get("/api/v1/products")).json()["items"]
    apples = next(p for p in products if p["name"] == "Red Apples Pack")  # stock = 0
    almonds = next(p for p in products if p["name"] == "Roasted Almonds")  # stock = 5

    r1 = await client.post(
        "/api/v1/automation/rules",
        json={
            "name": "Keep Apples Stocked",
            "store_id": store_id,
            "product_id": apples["id"],
            "minimum_quantity": 10,
            "reorder_quantity": 20,
            "is_active": True,
        },
    )
    assert r1.status_code == 201

    r2 = await client.post(
        "/api/v1/automation/rules",
        json={
            "name": "Huge Almond Order",
            "store_id": store_id,
            "product_id": almonds["id"],
            "minimum_quantity": 10,
            "reorder_quantity": 2000,
            "is_active": True,
        },
    )
    assert r2.status_code == 201

    check = (await client.post(f"/api/v1/automation/check?store_id={store_id}")).json()
    assert check["executed_count"] == 1
    assert check["failed_count"] == 1

    statuses = {log["rule_name"]: log["status"] for log in check["logs"]}
    assert statuses["Keep Apples Stocked"] == "EXECUTED"
    assert statuses["Huge Almond Order"] == "FAILED"

    inv_apples = (
        await client.get(f"/api/v1/inventory?store_id={store_id}&search=Apples")
    ).json()["items"][0]
    assert inv_apples["quantity"] == 20

    auto_ops = (await client.get("/api/v1/operations?source=automation")).json()
    assert auto_ops["total"] == 1

    check2 = (await client.post(f"/api/v1/automation/check?store_id={store_id}")).json()
    assert check2["executed_count"] == 0
    assert check2["skipped_count"] == 1

    assert (await client.get("/api/v1/finance/reconcile")).json()["is_balanced"] is True


async def test_demand_adaptation_and_non_destructive_reset(client: httpx.AsyncClient):
    store = (await client.get("/api/v1/stores")).json()[0]
    store_id = store["id"]

    sim = await client.post(
        "/api/v1/simulation/run",
        json={"days": 3, "seed": 101, "run_automation_daily": False},
    )
    assert sim.status_code == 200

    ops_before = (await client.get("/api/v1/operations")).json()["total"]
    rev_before = (await client.get("/api/v1/finance/summary")).json()["revenue"]
    profiles_before = {
        p["product_id"]: Decimal(p["current_demand"])
        for p in (await client.get(f"/api/v1/demand/profiles?store_id={store_id}")).json()
    }

    adapt = await client.post(
        "/api/v1/demand/adapt",
        json={"store_id": store_id, "alpha": "0.30", "lookback_days": 3},
    )
    assert adapt.status_code == 200
    adapt_data = adapt.json()
    assert adapt_data["adapted_count"] == len(profiles_before)

    for log in adapt_data["logs"]:
        prev = Decimal(log["previous_demand"])
        actual = Decimal(log["actual_demand"])
        new_d = Decimal(log["new_demand"])
        expected = (Decimal("0.30") * actual + Decimal("0.70") * prev).quantize(Decimal("0.01"))
        expected = max(Decimal("0.50"), min(Decimal("40.00"), expected))
        assert new_d == expected

    assert (await client.get("/api/v1/operations")).json()["total"] == ops_before
    assert (await client.get("/api/v1/finance/summary")).json()["revenue"] == rev_before

    reset = await client.post("/api/v1/demand/reset", json={"store_id": store_id})
    assert reset.status_code == 200
    assert reset.json()["reset_count"] == len(profiles_before)

    profiles_after_reset = (await client.get(f"/api/v1/demand/profiles?store_id={store_id}")).json()
    for p in profiles_after_reset:
        assert Decimal(p["current_demand"]) == Decimal(p["base_demand"])

    assert (
        len((await client.get(f"/api/v1/demand/logs?store_id={store_id}")).json())
        >= len(profiles_before) * 2
    )
    assert (await client.get("/api/v1/operations")).json()["total"] == ops_before


async def test_business_progression_and_multi_store_isolation(client: httpx.AsyncClient):
    store = (await client.get("/api/v1/stores")).json()[0]
    store_id = store["id"]

    assert (await client.post("/api/v1/progression/upgrade")).status_code == 409
    assert (
        await client.post(
            "/api/v1/stores", json={"name": "Downtown Branch", "initial_capital": "1000.00"}
        )
    ).status_code == 409

    products = (await client.get("/api/v1/products")).json()["items"]
    await client.post(
        "/api/v1/purchases",
        json={
            "store_id": store_id,
            "items": [{"product_id": p["id"], "quantity": 40} for p in products],
        },
    )

    for p in products[:6]:
        await client.post(
            "/api/v1/automation/rules",
            json={
                "name": f"Auto {p['name']}",
                "store_id": store_id,
                "product_id": p["id"],
                "minimum_quantity": 20,
                "reorder_quantity": 35,
                "is_active": True,
            },
        )

    sim1 = await client.post(
        "/api/v1/simulation/run",
        json={"days": 4, "seed": 777, "run_automation_daily": True},
    )
    assert sim1.status_code == 200

    status1 = (await client.get("/api/v1/progression/status")).json()
    assert status1["can_upgrade"] is True
    assert status1["next_stage"] == "shop"

    up1 = await client.post("/api/v1/progression/upgrade")
    assert up1.status_code == 200
    assert up1.json()["current_stage"] == "shop"

    sim2 = await client.post(
        "/api/v1/simulation/run",
        json={"days": 6, "seed": 888, "run_automation_daily": True},
    )
    assert sim2.status_code == 200

    up2 = await client.post("/api/v1/progression/upgrade")
    assert up2.status_code == 200
    assert up2.json()["current_stage"] == "chain"
    assert up2.json()["can_open_new_store"] is True

    branch_resp = await client.post(
        "/api/v1/stores",
        json={"name": "Harbor Market Branch", "initial_capital": "1200.00"},
    )
    assert branch_resp.status_code == 201
    branch = branch_resp.json()
    assert Decimal(branch["cash_balance"]) == Decimal("1200.00")
    assert branch["total_units_in_stock"] == 0

    store1_before = (await client.get(f"/api/v1/stores/{store_id}")).json()
    coffee = products[0]
    b_buy = await client.post(
        "/api/v1/purchases",
        json={
            "store_id": branch["id"],
            "items": [{"product_id": coffee["id"], "quantity": 10}],
        },
    )
    assert b_buy.status_code == 201

    store1_after = (await client.get(f"/api/v1/stores/{store_id}")).json()
    branch_after = (await client.get(f"/api/v1/stores/{branch['id']}")).json()
    assert store1_after["cash_balance"] == store1_before["cash_balance"]
    assert branch_after["total_units_in_stock"] == 10

    network = (await client.get("/api/v1/progression/network")).json()
    assert network["total_stores"] == 2
    assert (await client.get("/api/v1/finance/reconcile")).json()["is_balanced"] is True
    assert (
        await client.get(f"/api/v1/finance/reconcile?store_id={branch['id']}")
    ).json()["is_balanced"] is True
