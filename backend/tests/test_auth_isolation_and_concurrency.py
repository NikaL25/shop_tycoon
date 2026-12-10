"""Tests for JWT+Cookie+CSRF authentication, strict multi-user isolation, and SELECT FOR UPDATE concurrency."""

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import httpx
from httpx import ASGITransport
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.exceptions import InsufficientFundsError, InsufficientStockError
from app.models import Inventory, Operation, Product, Store, User
from app.schemas.operations import LineItemInput
from app.services.finance_service import FinanceService
from app.services.purchase_service import PurchaseService
from app.services.sales_service import SalesService


# ---------------------------------------------------------------------------
# 1. Authentication, Token Rotation, Revocation, CSRF & Access Control
# ---------------------------------------------------------------------------

async def test_unauthenticated_access_is_blocked(anon_client: httpx.AsyncClient):
    for method, path in [
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/stores"),
        ("GET", "/api/v1/products"),
        ("GET", "/api/v1/inventory"),
        ("GET", "/api/v1/operations"),
        ("GET", "/api/v1/finance/summary"),
        ("GET", "/api/v1/progression/status"),
        ("POST", "/api/v1/sales"),
        ("POST", "/api/v1/purchases"),
    ]:
        resp = await anon_client.request(method, path, json={})
        assert resp.status_code == 401, f"Expected 401 on {method} {path}, got {resp.status_code}"


async def test_register_duplicate_login_and_wrong_password(anon_client: httpx.AsyncClient):
    # Register succeeds and returns user without hashed_password + sets cookies + seeds starter store
    r1 = await anon_client.post(
        "/api/v1/auth/register",
        json={"email": "Alice@Example.com", "password": "StrongPassword123"},
    )
    assert r1.status_code == 201
    body = r1.json()
    assert body["user"]["email"] == "alice@example.com"
    assert "hashed_password" not in body["user"]
    assert "password" not in body["user"]
    assert body["access_token"]
    assert anon_client.cookies.get("access_token")
    assert anon_client.cookies.get("refresh_token")
    assert anon_client.cookies.get("csrf_token")

    # Duplicate email (case-insensitive) -> 409 Conflict
    r_dup = await anon_client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "password": "AnotherPassword123"},
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["error"]["code"] == "BUSINESS_RULE_VIOLATION"

    # Wrong password -> 401 Unauthorized
    r_bad = await anon_client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword999"},
    )
    assert r_bad.status_code == 401

    # Valid login -> 200 OK
    r_ok = await anon_client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["user"]["email"] == "alice@example.com"


async def test_csrf_required_for_cookie_mutating_requests(make_user_client):
    ac, _ = await make_user_client("csrf@shoptycoon.app", "StrongPassword123")
    store_id = (await ac.get("/api/v1/stores")).json()[0]["id"]
    coffee = next(
        p for p in (await ac.get("/api/v1/products")).json()["items"] if p["name"] == "Artisan Coffee"
    )

    # Remove X-CSRF-Token header while keeping HttpOnly auth cookies -> must be rejected with 403
    saved_csrf = ac.headers.pop("X-CSRF-Token")
    blocked = await ac.post(
        "/api/v1/sales",
        json={"store_id": store_id, "items": [{"product_id": coffee["id"], "quantity": 1}]},
    )
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "FORBIDDEN"

    # Restoring matching X-CSRF-Token header allows the request to succeed
    ac.headers["X-CSRF-Token"] = saved_csrf
    allowed = await ac.post(
        "/api/v1/sales",
        json={"store_id": store_id, "items": [{"product_id": coffee["id"], "quantity": 1}]},
    )
    assert allowed.status_code == 201


async def test_refresh_rotation_reuse_detection_and_logout(app_instance):
    transport = ASGITransport(app=app_instance)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        reg = await ac.post(
            "/api/v1/auth/register",
            json={"email": "tokens@shoptycoon.app", "password": "StrongPassword123"},
        )
        assert reg.status_code == 201
        old_refresh = ac.cookies.get("refresh_token")
        assert old_refresh is not None
        ac.headers["X-CSRF-Token"] = ac.cookies.get("csrf_token", "")

        # Rotate refresh token
        ref = await ac.post("/api/v1/auth/refresh")
        assert ref.status_code == 200
        new_refresh = ac.cookies.get("refresh_token")
        assert new_refresh is not None
        assert new_refresh != old_refresh
        ac.headers["X-CSRF-Token"] = ac.cookies.get("csrf_token", "")

        # Reuse of the OLD (already rotated) refresh token must fail AND revoke the user's family
        reuse_resp = await ac.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": old_refresh},
        )
        assert reuse_resp.status_code == 401

        # Even the previously valid new_refresh must now be revoked because reuse was detected!
        post_reuse = await ac.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": new_refresh},
        )
        assert post_reuse.status_code == 401

        # Fresh login + logout must revoke refresh token cleanly
        login = await ac.post(
            "/api/v1/auth/login",
            json={"email": "tokens@shoptycoon.app", "password": "StrongPassword123"},
        )
        assert login.status_code == 200
        logout_refresh = ac.cookies.get("refresh_token")
        ac.headers["X-CSRF-Token"] = ac.cookies.get("csrf_token", "")

        out = await ac.post("/api/v1/auth/logout")
        assert out.status_code == 200

        after_logout = await ac.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": logout_refresh},
        )
        assert after_logout.status_code == 401


async def test_expired_token_and_inactive_user_rejected(
    anon_client: httpx.AsyncClient,
    make_user_client,
    session_factory: async_sessionmaker[AsyncSession],
):
    ac, auth_data = await make_user_client("expiry@shoptycoon.app", "StrongPassword123")
    user_id = auth_data["user"]["id"]

    # 1. Craft expired access token -> 401 TOKEN_EXPIRED
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    expired_token = jwt.encode(
        {
            "sub": str(user_id),
            "type": "access",
            "iat": int((past - timedelta(minutes=5)).timestamp()),
            "exp": int(past.timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    resp_exp = await anon_client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert resp_exp.status_code == 401
    assert resp_exp.json()["error"]["code"] == "UNAUTHORIZED"

    # 2. Deactivate user -> existing valid token and login must both fail with 401
    async with session_factory() as db:
        user = await db.get(User, user_id)
        assert user is not None
        user.is_active = False
        await db.commit()

    resp_inactive = await ac.get("/api/v1/stores")
    assert resp_inactive.status_code == 401


# ---------------------------------------------------------------------------
# 2. Strict Multi-User Data Isolation
# ---------------------------------------------------------------------------

async def test_strict_multi_user_data_isolation(make_user_client):
    client_a, _ = await make_user_client("usera@shoptycoon.app", "StrongPassword123")
    client_b, _ = await make_user_client("userb@shoptycoon.app", "StrongPassword123")

    store_a = (await client_a.get("/api/v1/stores")).json()[0]
    store_b = (await client_b.get("/api/v1/stores")).json()[0]
    assert store_a["id"] != store_b["id"]

    # User B creates a custom product, an automation rule, and executes a sale
    suppliers = (await client_b.get("/api/v1/suppliers")).json()
    prod_b = (
        await client_b.post(
            "/api/v1/products",
            json={
                "sku": "PRIV-001",
                "name": "User B Secret Tea",
                "description": "Private SKU.",
                "category": "Beverages",
                "icon": "coffee",
                "supplier_id": suppliers[0]["id"],
                "base_purchase_price": "1.00",
                "base_selling_price": "3.00",
                "base_demand": "2.00",
            },
        )
    ).json()

    coffee = next(
        p for p in (await client_b.get("/api/v1/products")).json()["items"] if p["name"] == "Artisan Coffee"
    )
    rule_b = (
        await client_b.post(
            "/api/v1/automation/rules",
            json={
                "name": "User B Coffee Rule",
                "store_id": store_b["id"],
                "product_id": coffee["id"],
                "minimum_quantity": 5,
                "reorder_quantity": 10,
                "is_active": True,
            },
        )
    ).json()

    sale_b = (
        await client_b.post(
            "/api/v1/sales",
            json={"store_id": store_b["id"], "items": [{"product_id": coffee["id"], "quantity": 2}]},
        )
    ).json()

    # User A MUST NOT see User B's stores, operations, products, or automation rules
    a_stores = (await client_a.get("/api/v1/stores")).json()
    assert [s["id"] for s in a_stores] == [store_a["id"]]

    assert (await client_a.get(f"/api/v1/stores/{store_b['id']}")).status_code == 404
    assert (await client_a.get(f"/api/v1/operations/{sale_b['id']}")).status_code == 404
    assert (await client_a.get(f"/api/v1/operations?store_id={store_b['id']}")).status_code == 404
    assert (await client_a.get(f"/api/v1/inventory?store_id={store_b['id']}")).status_code == 404
    assert (await client_a.get(f"/api/v1/finance/summary?store_id={store_b['id']}")).status_code == 404
    assert (await client_a.get(f"/api/v1/demand/profiles?store_id={store_b['id']}")).status_code == 404

    a_product_ids = {p["id"] for p in (await client_a.get("/api/v1/products")).json()["items"]}
    assert prod_b["id"] not in a_product_ids
    assert (
        await client_a.patch(f"/api/v1/products/{prod_b['id']}", json={"name": "Hijacked"})
    ).status_code == 404

    # User A MUST NOT sell or buy inside User B's store
    store_b_before = (await client_b.get(f"/api/v1/stores/{store_b['id']}")).json()
    assert (
        await client_a.post(
            "/api/v1/sales",
            json={"store_id": store_b["id"], "items": [{"product_id": coffee["id"], "quantity": 1}]},
        )
    ).status_code == 404
    assert (
        await client_a.post(
            "/api/v1/purchases",
            json={"store_id": store_b["id"], "items": [{"product_id": coffee["id"], "quantity": 5}]},
        )
    ).status_code == 404

    # User A MUST NOT modify or delete User B's automation rules
    assert (
        await client_a.patch(
            f"/api/v1/automation/rules/{rule_b['id']}",
            json={"is_active": False},
        )
    ).status_code == 404
    assert (await client_a.delete(f"/api/v1/automation/rules/{rule_b['id']}")).status_code == 404

    # User B's store cash and automation rule remain completely untouched
    store_b_after = (await client_b.get(f"/api/v1/stores/{store_b['id']}")).json()
    assert store_b_after["cash_balance"] == store_b_before["cash_balance"]
    b_rules = (await client_b.get("/api/v1/automation/rules")).json()
    assert len(b_rules) == 1 and b_rules[0]["is_active"] is True


# ---------------------------------------------------------------------------
# 3. Real Concurrent PostgreSQL SELECT ... FOR UPDATE Locking Tests
# ---------------------------------------------------------------------------

async def test_concurrent_sales_last_unit_pessimistic_row_locking(
    make_user_client,
    session_factory: async_sessionmaker[AsyncSession],
):
    """
    Two independent async PostgreSQL transactions simultaneously try to sell the
    last remaining unit of Artisan Coffee. With SELECT ... FOR UPDATE on Inventory:
      - Strictly 1 succeeds
      - Strictly 1 fails with InsufficientStockError (HTTP 409)
      - Final stock is strictly 0 (never negative)
      - Strictly 1 sale operation exists and financial reconciliation passes
    """
    _, auth_data = await make_user_client("race@shoptycoon.app", "StrongPassword123")
    owner_id = auth_data["user"]["id"]

    # Set Artisan Coffee stock to strictly 1 unit
    async with session_factory() as setup_db:
        store = await setup_db.scalar(select(Store).where(Store.owner_id == owner_id))
        coffee = await setup_db.scalar(select(Product).where(Product.name == "Artisan Coffee"))
        assert store is not None and coffee is not None
        inv = await setup_db.scalar(
            select(Inventory).where(
                Inventory.store_id == store.id, Inventory.product_id == coffee.id
            )
        )
        assert inv is not None
        # Sell down from 14 to 1 via real SalesService so ledger stays reconciled
        await SalesService.execute_sale(
            setup_db,
            owner_id=owner_id,
            store_id=store.id,
            items=[LineItemInput(product_id=coffee.id, quantity=inv.quantity - 1)],
        )
        store_id = store.id
        coffee_id = coffee.id

    async def attempt_sale() -> str:
        async with session_factory() as db:
            try:
                await SalesService.execute_sale(
                    db,
                    owner_id=owner_id,
                    store_id=store_id,
                    items=[LineItemInput(product_id=coffee_id, quantity=1)],
                )
                return "SUCCESS"
            except InsufficientStockError as exc:
                assert exc.status_code == 409
                return "CONFLICT_409"

    # Execute 2 concurrent transactions on separate PostgreSQL connections simultaneously
    results = await asyncio.gather(attempt_sale(), attempt_sale())
    assert sorted(results) == ["CONFLICT_409", "SUCCESS"]

    # Verify final stock is strictly 0, sale count increased by strictly 1, and ledger reconciles
    async with session_factory() as verify_db:
        inv_after = await verify_db.scalar(
            select(Inventory).where(
                Inventory.store_id == store_id, Inventory.product_id == coffee_id
            )
        )
        assert inv_after is not None
        assert inv_after.quantity == 0

        sales = (
            await verify_db.scalars(
                select(Operation).where(
                    Operation.store_id == store_id, Operation.operation_type == "sale"
                )
            )
        ).all()
        assert len(sales) == 2  # 1 setup sale + strictly 1 winning concurrent sale

        recon = await FinanceService.reconcile(verify_db, owner_id=owner_id, store_id=store_id)
        assert recon.is_balanced is True


async def test_concurrent_multi_item_sales_opposite_order_no_deadlock(
    make_user_client,
    session_factory: async_sessionmaker[AsyncSession],
):
    """
    Two concurrent multi-item sales request products [A, B] and [B, A] in opposite order.
    Sorting FOR UPDATE locks by product_id ASC prevents deadlocks; strictly 1 wins, 1 gets 409.
    """
    _, auth_data = await make_user_client("deadlock@shoptycoon.app", "StrongPassword123")
    owner_id = auth_data["user"]["id"]

    async with session_factory() as setup_db:
        store = await setup_db.scalar(select(Store).where(Store.owner_id == owner_id))
        coffee = await setup_db.scalar(select(Product).where(Product.name == "Artisan Coffee"))
        chips = await setup_db.scalar(select(Product).where(Product.name == "Crispy Potato Chips"))
        assert store is not None and coffee is not None and chips is not None
        inv_coffee = await setup_db.scalar(
            select(Inventory).where(
                Inventory.store_id == store.id, Inventory.product_id == coffee.id
            )
        )
        inv_chips = await setup_db.scalar(
            select(Inventory).where(
                Inventory.store_id == store.id, Inventory.product_id == chips.id
            )
        )
        assert inv_coffee is not None and inv_chips is not None
        # Ensure chips has at least 1 unit (buy 1 if seeded at 0), and bring both to strictly 1 unit
        if inv_chips.quantity == 0:
            await PurchaseService.execute_purchase(
                setup_db,
                owner_id=owner_id,
                store_id=store.id,
                items=[LineItemInput(product_id=chips.id, quantity=1)],
            )
            await setup_db.refresh(inv_chips)
        sell_down: list[LineItemInput] = []
        if inv_coffee.quantity > 1:
            sell_down.append(LineItemInput(product_id=coffee.id, quantity=inv_coffee.quantity - 1))
        if inv_chips.quantity > 1:
            sell_down.append(LineItemInput(product_id=chips.id, quantity=inv_chips.quantity - 1))
        if sell_down:
            await SalesService.execute_sale(
                setup_db,
                owner_id=owner_id,
                store_id=store.id,
                items=sell_down,
            )
        store_id, p1, p2 = store.id, coffee.id, chips.id

    async def sell_order(first_pid: int, second_pid: int) -> str:
        async with session_factory() as db:
            try:
                await SalesService.execute_sale(
                    db,
                    owner_id=owner_id,
                    store_id=store_id,
                    items=[
                        LineItemInput(product_id=first_pid, quantity=1),
                        LineItemInput(product_id=second_pid, quantity=1),
                    ],
                )
                return "SUCCESS"
            except InsufficientStockError:
                return "CONFLICT_409"

    results = await asyncio.gather(sell_order(p1, p2), sell_order(p2, p1))
    assert sorted(results) == ["CONFLICT_409", "SUCCESS"]

    async with session_factory() as verify_db:
        for pid in (p1, p2):
            inv = await verify_db.scalar(
                select(Inventory).where(Inventory.store_id == store_id, Inventory.product_id == pid)
            )
            assert inv is not None and inv.quantity == 0
        recon = await FinanceService.reconcile(verify_db, owner_id=owner_id, store_id=store_id)
        assert recon.is_balanced is True


async def test_concurrent_purchases_cash_limit_row_locking(
    make_user_client,
    session_factory: async_sessionmaker[AsyncSession],
):
    """
    Two concurrent purchases each cost $900 when the store only has ~$1,400 cash.
    Store row FOR UPDATE locking serializes the cash check: strictly 1 succeeds,
    strictly 1 raises InsufficientFundsError, and cash never goes negative.
    """
    _, auth_data = await make_user_client("buyrace@shoptycoon.app", "StrongPassword123")
    owner_id = auth_data["user"]["id"]

    async with session_factory() as setup_db:
        store = await setup_db.scalar(select(Store).where(Store.owner_id == owner_id))
        coffee = await setup_db.scalar(select(Product).where(Product.name == "Artisan Coffee"))
        assert store is not None and coffee is not None
        store_id, coffee_id = store.id, coffee.id

    # 500 coffees * $1.80 = $900.00 (affordable once, not twice out of ~$1,400)
    async def attempt_purchase() -> str:
        async with session_factory() as db:
            try:
                await PurchaseService.execute_purchase(
                    db,
                    owner_id=owner_id,
                    store_id=store_id,
                    items=[LineItemInput(product_id=coffee_id, quantity=500)],
                )
                return "SUCCESS"
            except InsufficientFundsError:
                return "INSUFFICIENT_FUNDS"

    results = await asyncio.gather(attempt_purchase(), attempt_purchase())
    assert sorted(results) == ["INSUFFICIENT_FUNDS", "SUCCESS"]

    async with session_factory() as verify_db:
        bal = await FinanceService.get_cash_balance(
            verify_db, owner_id=owner_id, store_id=store_id
        )
        assert bal >= Decimal("0.00")
        recon = await FinanceService.reconcile(verify_db, owner_id=owner_id, store_id=store_id)
        assert recon.is_balanced is True
