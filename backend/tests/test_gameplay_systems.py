"""Tests for simulation, seed reproducibility, automation, demand adaptation, progression, and multi-store."""

from decimal import Decimal
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database.seed import seed_initial_data
from app.database.session import Base, create_db_engine
from app.services.finance_service import FinanceService
from app.services.simulation_service import SimulationService


def test_simulation_is_reproducible_with_same_seed(tmp_path: Path):
    def run_isolated(name: str, seed: int):
        eng = create_db_engine(f"sqlite:///{(tmp_path / name).as_posix()}")
        Base.metadata.create_all(bind=eng)
        SessionMaker = sessionmaker(
            bind=eng, autocommit=False, autoflush=False, expire_on_commit=False
        )
        with SessionMaker() as db:
            seed_initial_data(db)
            sim = SimulationService.run_days(db, days=3, seed=seed, run_automation_daily=False)
            summary = FinanceService.get_summary(db)
            recon = FinanceService.reconcile(db)
            assert recon.is_balanced is True
        eng.dispose()
        return sim, summary

    sim_a, sum_a = run_isolated("run_a.db", seed=4242)
    sim_b, sum_b = run_isolated("run_b.db", seed=4242)

    assert sim_a.total_customers == sim_b.total_customers
    assert sim_a.total_successful_sales == sim_b.total_successful_sales
    assert sim_a.total_missed_sales == sim_b.total_missed_sales
    assert sim_a.total_revenue == sim_b.total_revenue
    assert sum_a.cash_balance == sum_b.cash_balance
    assert sum_a.net_profit == sum_b.net_profit


def test_automation_executes_via_purchase_service_and_logs_failures(client: TestClient):
    store = client.get("/api/v1/stores").json()[0]
    store_id = store["id"]
    products = client.get("/api/v1/products").json()["items"]
    apples = next(p for p in products if p["name"] == "Red Apples Pack")  # stock = 0
    almonds = next(p for p in products if p["name"] == "Roasted Almonds")  # stock = 5

    # Rule 1: Apples < 10 -> reorder 20 (affordable: 20 * $1.60 = $32.00)
    r1 = client.post(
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

    # Rule 2: Almonds < 10 -> reorder 2000 (unaffordable: $4,400 > balance -> must log FAILED)
    r2 = client.post(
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

    check = client.post(f"/api/v1/automation/check?store_id={store_id}").json()
    assert check["executed_count"] == 1
    assert check["failed_count"] == 1

    statuses = {log["rule_name"]: log["status"] for log in check["logs"]}
    assert statuses["Keep Apples Stocked"] == "EXECUTED"
    assert statuses["Huge Almond Order"] == "FAILED"

    # Verify apples stock increased to 20 and operation was recorded with source=automation
    inv_apples = client.get(
        f"/api/v1/inventory?store_id={store_id}&search=Apples"
    ).json()["items"][0]
    assert inv_apples["quantity"] == 20

    auto_ops = client.get("/api/v1/operations?source=automation").json()
    assert auto_ops["total"] == 1

    # Running check again immediately should NOT double-order Apples (stock 20 >= 10)
    check2 = client.post(f"/api/v1/automation/check?store_id={store_id}").json()
    assert check2["executed_count"] == 0
    assert check2["skipped_count"] == 1

    # Finances still reconcile cleanly
    assert client.get("/api/v1/finance/reconcile").json()["is_balanced"] is True


def test_demand_adaptation_and_non_destructive_reset(client: TestClient):
    store = client.get("/api/v1/stores").json()[0]
    store_id = store["id"]

    # Simulate 3 days so we have real sales data
    sim = client.post(
        "/api/v1/simulation/run",
        json={"days": 3, "seed": 101, "run_automation_daily": False},
    )
    assert sim.status_code == 200

    ops_before = client.get("/api/v1/operations").json()["total"]
    rev_before = client.get("/api/v1/finance/summary").json()["revenue"]
    profiles_before = {
        p["product_id"]: Decimal(p["current_demand"])
        for p in client.get(f"/api/v1/demand/profiles?store_id={store_id}").json()
    }

    # Run exponential smoothing adaptation (alpha = 0.30)
    adapt = client.post(
        "/api/v1/demand/adapt",
        json={"store_id": store_id, "alpha": "0.30", "lookback_days": 3},
    )
    assert adapt.status_code == 200
    adapt_data = adapt.json()
    assert adapt_data["adapted_count"] == len(profiles_before)

    # Verify formula D_new = 0.3 * A + 0.7 * D_old on returned logs
    for log in adapt_data["logs"]:
        prev = Decimal(log["previous_demand"])
        actual = Decimal(log["actual_demand"])
        new_d = Decimal(log["new_demand"])
        expected = (Decimal("0.30") * actual + Decimal("0.70") * prev).quantize(Decimal("0.01"))
        expected = max(Decimal("0.50"), min(Decimal("40.00"), expected))
        assert new_d == expected

    # Past operations and revenue MUST NOT change
    assert client.get("/api/v1/operations").json()["total"] == ops_before
    assert client.get("/api/v1/finance/summary").json()["revenue"] == rev_before

    # Reset adaptation parameters — must restore base_demand and KEEP all logs & sales
    reset = client.post("/api/v1/demand/reset", json={"store_id": store_id})
    assert reset.status_code == 200
    assert reset.json()["reset_count"] == len(profiles_before)

    profiles_after_reset = client.get(f"/api/v1/demand/profiles?store_id={store_id}").json()
    for p in profiles_after_reset:
        assert Decimal(p["current_demand"]) == Decimal(p["base_demand"])

    # Logs and operations were preserved (not deleted!)
    assert len(client.get(f"/api/v1/demand/logs?store_id={store_id}").json()) >= len(profiles_before) * 2
    assert client.get("/api/v1/operations").json()["total"] == ops_before


def test_business_progression_and_multi_store_isolation(client: TestClient):
    store = client.get("/api/v1/stores").json()[0]
    store_id = store["id"]

    # Initially cannot upgrade or open a second store
    assert client.post("/api/v1/progression/upgrade").status_code == 409
    assert (
        client.post(
            "/api/v1/stores", json={"name": "Downtown Branch", "initial_capital": "1000.00"}
        ).status_code
        == 409
    )

    # Restock products and simulate enough days to meet Stage 2 (Shop) and Stage 3 (Chain) targets
    products = client.get("/api/v1/products").json()["items"]
    client.post(
        "/api/v1/purchases",
        json={
            "store_id": store_id,
            "items": [{"product_id": p["id"], "quantity": 40} for p in products],
        },
    )

    # Add automation for top sellers so stock stays full during simulation
    for p in products[:6]:
        client.post(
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

    # Simulate 4 days -> unlock Stage 2 (Neighborhood Shop)
    sim1 = client.post(
        "/api/v1/simulation/run",
        json={"days": 4, "seed": 777, "run_automation_daily": True},
    )
    assert sim1.status_code == 200

    status1 = client.get("/api/v1/progression/status").json()
    assert status1["can_upgrade"] is True
    assert status1["next_stage"] == "shop"

    up1 = client.post("/api/v1/progression/upgrade")
    assert up1.status_code == 200
    assert up1.json()["current_stage"] == "shop"

    # Simulate 6 more days -> unlock Stage 3 (Retail Chain)
    sim2 = client.post(
        "/api/v1/simulation/run",
        json={"days": 6, "seed": 888, "run_automation_daily": True},
    )
    assert sim2.status_code == 200

    up2 = client.post("/api/v1/progression/upgrade")
    assert up2.status_code == 200
    assert up2.json()["current_stage"] == "chain"
    assert up2.json()["can_open_new_store"] is True

    # Open a second store branch with independent capital & stock
    branch_resp = client.post(
        "/api/v1/stores",
        json={"name": "Harbor Market Branch", "initial_capital": "1200.00"},
    )
    assert branch_resp.status_code == 201
    branch = branch_resp.json()
    assert Decimal(branch["cash_balance"]) == Decimal("1200.00")
    assert branch["total_units_in_stock"] == 0

    # Purchase in Branch #2 must NOT affect Store #1 cash or inventory
    store1_before = client.get(f"/api/v1/stores/{store_id}").json()
    coffee = products[0]
    b_buy = client.post(
        "/api/v1/purchases",
        json={
            "store_id": branch["id"],
            "items": [{"product_id": coffee["id"], "quantity": 10}],
        },
    )
    assert b_buy.status_code == 201

    store1_after = client.get(f"/api/v1/stores/{store_id}").json()
    branch_after = client.get(f"/api/v1/stores/{branch['id']}").json()
    assert store1_after["cash_balance"] == store1_before["cash_balance"]
    assert branch_after["total_units_in_stock"] == 10

    # Network analytics aggregates both stores and global reconciliation passes!
    network = client.get("/api/v1/progression/network").json()
    assert network["total_stores"] == 2
    assert client.get("/api/v1/finance/reconcile").json()["is_balanced"] is True
    assert client.get(f"/api/v1/finance/reconcile?store_id={branch['id']}").json()["is_balanced"] is True
