"""
Reproducible 3-5 minute end-to-end demo script for Shop Tycoon.
Runs against a live local backend (http://127.0.0.1:8000) and demonstrates:
1. Initial capital & starting stock
2. Receiving a wholesale delivery (purchase)
3. Completing a manual customer sale
4. Checking finances & owner withdrawal
5. Running seeded multi-day simulation
6. Setting up & triggering an auto-reorder automation rule
7. Adapting demand forecasts with Exponential Smoothing (alpha=0.30)
8. Running the 6-point Financial Reconciliation audit
9. Upgrading business stage (Street Stall -> Neighborhood Shop)

Usage:
    python scripts/demo.py
"""

from decimal import Decimal
import sys
import httpx

BASE_URL = "http://127.0.0.1:8000/api/v1"


def main() -> int:
    print("=" * 72)
    print("SHOP TYCOON — REPRODUCIBLE DEMO WALKTHROUGH")
    print("=" * 72)

    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        # 0. Health check
        health = client.get("/health")
        health.raise_for_status()
        print(f"[OK] Backend healthy: {health.json()}")

        # 1. Inspect starting store & capital
        stores = client.get("/stores").json()
        store = stores[0]
        store_id = store["id"]
        print(
            f"\n1. Starting Store: {store['name']} (Stage: {store['store_type']}) "
            f"| Cash: ${store['cash_balance']} | Stock units: {store['total_units_in_stock']}"
        )

        products = client.get("/products").json()["items"]
        coffee = next(p for p in products if p["name"] == "Artisan Coffee")
        chips = next(p for p in products if p["name"] == "Crispy Potato Chips")
        croissant = next(p for p in products if p["name"] == "Butter Croissant")
        apples = next(p for p in products if p["name"] == "Red Apples Pack")

        # 2. Receive a wholesale purchase
        buy = client.post(
            "/purchases",
            json={
                "store_id": store_id,
                "items": [
                    {"product_id": coffee["id"], "quantity": 12},
                    {"product_id": chips["id"], "quantity": 25},
                    {"product_id": croissant["id"], "quantity": 15},
                    {"product_id": apples["id"], "quantity": 15},
                ],
                "description": "Demo wholesale restock (Coffee, Chips, Croissants, Apples)",
            },
        )
        buy.raise_for_status()
        buy_data = buy.json()
        print(
            f"2. Received Purchase #{buy_data['id']}: -${buy_data['total_amount']} "
            f"| New cash: ${buy_data['balance_after']}"
        )

        # 3. Complete a customer sale
        sale = client.post(
            "/sales",
            json={
                "store_id": store_id,
                "items": [
                    {"product_id": coffee["id"], "quantity": 5},
                    {"product_id": chips["id"], "quantity": 4},
                ],
                "description": "Demo direct counter sale",
            },
        )
        sale.raise_for_status()
        sale_data = sale.json()
        print(
            f"3. Completed Sale #{sale_data['id']}: +${sale_data['total_amount']} "
            f"| New cash: ${sale_data['balance_after']}"
        )

        # 4. Set up automation rule (if not already present)
        existing_rules = client.get(f"/automation/rules?store_id={store_id}").json()
        if not any(r["product_id"] == coffee["id"] for r in existing_rules):
            rule = client.post(
                "/automation/rules",
                json={
                    "name": "Auto-Restock Artisan Coffee",
                    "store_id": store_id,
                    "product_id": coffee["id"],
                    "minimum_quantity": 15,
                    "reorder_quantity": 30,
                    "is_active": True,
                },
            )
            rule.raise_for_status()
            print(f"4. Created Automation Rule: {rule.json()['name']}")
        else:
            print("4. Automation rule for Artisan Coffee already configured.")

        # 5. Simulate 5 reproducible game days (seed=2026)
        sim = client.post(
            "/simulation/run",
            json={"days": 5, "seed": 2026, "run_automation_daily": True},
        )
        sim.raise_for_status()
        sim_data = sim.json()
        print(
            f"5. Simulated Days {sim_data['start_day']}..{sim_data['end_day']} (seed={sim_data['seed_used']}): "
            f"{sim_data['total_customers']} visitors, {sim_data['total_successful_sales']} sales, "
            f"${sim_data['total_revenue']} revenue, {sim_data['automation_triggers']} auto-reorder(s)"
        )

        # 6. Run Exponential Smoothing Demand Adaptation
        adapt = client.post(
            "/demand/adapt",
            json={"store_id": store_id, "alpha": "0.30", "lookback_days": 4},
        )
        adapt.raise_for_status()
        adapt_data = adapt.json()
        print(
            f"6. Adapted {adapt_data['adapted_count']} demand forecasts using alpha={adapt_data['alpha_used']}"
        )

        # 7. Owner profit withdrawal (separate from net profit)
        summary_before = client.get(f"/finance/summary?store_id={store_id}").json()
        if Decimal(summary_before["cash_balance"]) >= Decimal("50.00"):
            w = client.post(
                "/finance/withdrawals",
                json={
                    "store_id": store_id,
                    "amount": "50.00",
                    "description": "Demo owner payout",
                },
            )
            w.raise_for_status()
            print("7. Owner withdrew $50.00 (tracked separately from Net Profit)")

        # 8. Financial summary & 6-point Reconciliation Audit
        summary = client.get(f"/finance/summary?store_id={store_id}").json()
        recon = client.get(f"/finance/reconcile?store_id={store_id}").json()
        print("\n8. Financial Summary:")
        print(f"   Cash Balance:      ${summary['cash_balance']}")
        print(f"   Revenue:           ${summary['revenue']}")
        print(f"   COGS:              ${summary['cogs']}")
        print(f"   Gross Profit:      ${summary['gross_profit']}")
        print(f"   Operating Exp.:    ${summary['operating_expenses']}")
        print(f"   Net Profit:        ${summary['net_profit']}")
        print(f"   Inventory Value:   ${summary['inventory_value']}")
        print(f"   Owner Withdrawals: ${summary['owner_withdrawals']}")
        print(f"   Reconciliation:    {'BALANCED (ALL 6 CHECKS PASSED)' if recon['is_balanced'] else 'FAILED'}")

        # 9. Business Progression status
        prog = client.get("/progression/status").json()
        print(
            f"\n9. Business Progression: {prog['current_stage_title']} (Day {prog['current_day']}) "
            f"| Upgrade Ready: {prog['can_upgrade']}"
        )
        if prog["can_upgrade"]:
            up = client.post("/progression/upgrade")
            up.raise_for_status()
            print(f"   Upgraded business to: {up.json()['current_stage_title']}!")

    print("\nDemo completed cleanly!")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except httpx.ConnectError:
        print("ERROR: Could not connect to backend at http://127.0.0.1:8000.")
        print("Start the backend first: cd backend && .venv\\Scripts\\uvicorn app.main:app --reload")
        raise SystemExit(1)
