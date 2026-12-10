"""Async SimulationService: reproducible per-user multi-day traffic & sales simulation."""

from collections import defaultdict
from decimal import Decimal
import json
import random
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.config import settings
from app.core.decimal_utils import ZERO, to_money
from app.core.exceptions import AppError
from app.models import (
    BusinessState,
    DemandProfile,
    GameDay,
    Inventory,
    Product,
    Store,
)
from app.schemas.gameplay import GameDayResponse, SimulationRunResponse
from app.schemas.operations import LineItemInput
from app.services.automation_service import AutomationService
from app.services.finance_service import FinanceService
from app.services.sales_service import SalesService


LEVEL_TRAFFIC_MULTIPLIER = {
    1: Decimal("1.00"),
    2: Decimal("1.35"),
    3: Decimal("1.55"),
}


class SimulationService:
    """Generates seeded game days per user by routing every sale through SalesService."""

    @staticmethod
    def _day_to_response(day: GameDay) -> GameDayResponse:
        rev = to_money(day.total_revenue)
        cogs = to_money(day.total_cogs)
        exp = to_money(day.total_operating_expenses)
        net = to_money(rev - cogs - exp)
        details = {}
        if day.summary_json:
            try:
                details = json.loads(day.summary_json)
            except json.JSONDecodeError:
                details = {}
        return GameDayResponse(
            id=day.id,
            day_number=day.day_number,
            seed=day.seed,
            total_customers=day.total_customers,
            successful_sales=day.successful_sales,
            missed_sales=day.missed_sales,
            total_revenue=rev,
            total_cogs=cogs,
            total_operating_expenses=exp,
            net_profit=net,
            details=details,
            created_at=day.created_at,
        )

    @classmethod
    async def list_days(
        cls, db: AsyncSession, *, owner_id: int, limit: int = 30
    ) -> list[GameDayResponse]:
        days = (
            await db.scalars(
                select(GameDay)
                .where(GameDay.owner_id == owner_id)
                .order_by(GameDay.day_number.desc())
                .limit(limit)
            )
        ).all()
        return [cls._day_to_response(d) for d in days]

    @classmethod
    async def run_days(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        days: int = 1,
        seed: int | None = None,
        run_automation_daily: bool = True,
    ) -> SimulationRunResponse:
        if days < 1 or days > settings.max_simulation_days_per_run:
            raise AppError(
                f"You can simulate between 1 and {settings.max_simulation_days_per_run} days at a time."
            )

        active_stores = (
            await db.scalars(
                select(Store)
                .where(Store.owner_id == owner_id, Store.status == "active")
                .order_by(Store.id.asc())
            )
        ).all()
        if not active_stores:
            raise AppError("There are no active stores available to simulate.")

        state = await db.scalar(
            select(BusinessState).where(BusinessState.owner_id == owner_id)
        )
        if state is None:
            state = BusinessState(owner_id=owner_id, stage="kiosk", current_day=0)
            db.add(state)
            await db.flush()

        seed_used = seed if seed is not None else random.randint(1, 999_999)
        rng = random.Random(seed_used)

        start_day = state.current_day + 1
        simulated_days: list[GameDayResponse] = []
        total_customers_all = 0
        total_sales_all = 0
        total_missed_all = 0
        total_revenue_all = ZERO
        total_expenses_all = ZERO
        total_auto_triggers = 0
        operations_budget = settings.max_operations_per_simulation

        for _ in range(days):
            state.current_day += 1
            day_number = state.current_day

            game_day = GameDay(
                owner_id=owner_id,
                day_number=day_number,
                seed=seed_used,
                total_customers=0,
                successful_sales=0,
                missed_sales=0,
                total_revenue=ZERO,
                total_cogs=ZERO,
                total_operating_expenses=ZERO,
            )
            db.add(game_day)
            await db.flush()

            day_customers = 0
            day_successful_sales = 0
            day_missed_sales = 0
            day_revenue = ZERO
            day_cogs = ZERO
            day_expenses = ZERO

            sold_by_product: dict[str, int] = defaultdict(int)
            missed_by_product: dict[str, int] = defaultdict(int)
            store_summaries: list[dict] = []

            for store in active_stores:
                profiles = (
                    await db.scalars(
                        select(DemandProfile)
                        .options(joinedload(DemandProfile.product))
                        .where(DemandProfile.store_id == store.id)
                        .order_by(DemandProfile.product_id.asc())
                    )
                ).unique().all()
                active_profiles = [p for p in profiles if p.product and p.product.is_active]
                if not active_profiles:
                    continue

                mult = LEVEL_TRAFFIC_MULTIPLIER.get(store.level, Decimal("1.00"))
                weights = [float(Decimal(p.current_demand) * mult) for p in active_profiles]
                total_expected_units = sum(weights)

                base_customers = max(4, int(round(total_expected_units / 2.2)))
                jitter = rng.uniform(0.82, 1.18)
                store_customers = max(3, min(45, int(round(base_customers * jitter))))

                store_sales = 0
                store_missed = 0
                store_revenue = ZERO

                for cust_idx in range(1, store_customers + 1):
                    if operations_budget <= 0:
                        break
                    day_customers += 1

                    basket_size = rng.choices([1, 2, 3], weights=[0.55, 0.32, 0.13], k=1)[0]
                    chosen_profiles = rng.choices(active_profiles, weights=weights, k=basket_size)

                    desired_qty_by_prod: dict[int, int] = defaultdict(int)
                    prod_lookup: dict[int, Product] = {}
                    for prof in chosen_profiles:
                        desired_qty_by_prod[prof.product_id] += rng.choices(
                            [1, 2], weights=[0.78, 0.22], k=1
                        )[0]
                        prod_lookup[prof.product_id] = prof.product

                    sale_lines: list[LineItemInput] = []
                    customer_missed_any = False

                    for prod_id, want_qty in desired_qty_by_prod.items():
                        inv = await db.scalar(
                            select(Inventory).where(
                                Inventory.store_id == store.id,
                                Inventory.product_id == prod_id,
                            )
                        )
                        avail = inv.quantity if inv is not None else 0
                        if avail >= want_qty:
                            sale_lines.append(LineItemInput(product_id=prod_id, quantity=want_qty))
                        elif avail > 0:
                            sale_lines.append(LineItemInput(product_id=prod_id, quantity=avail))
                            missed_by_product[prod_lookup[prod_id].name] += want_qty - avail
                            customer_missed_any = True
                        else:
                            missed_by_product[prod_lookup[prod_id].name] += want_qty
                            customer_missed_any = True

                    if sale_lines:
                        op = await SalesService.execute_sale(
                            db,
                            owner_id=owner_id,
                            store_id=store.id,
                            items=sale_lines,
                            description=f"Day {day_number} Customer #{cust_idx} at {store.name}",
                            source="simulation",
                            game_day_id=game_day.id,
                            commit=False,
                        )
                        operations_budget -= 1
                        day_successful_sales += 1
                        store_sales += 1
                        day_revenue = to_money(day_revenue + op.total_amount)
                        store_revenue = to_money(store_revenue + op.total_amount)

                        for item in op.items:
                            sold_by_product[prod_lookup[item.product_id].name] += item.quantity
                            day_cogs = to_money(
                                day_cogs + (Decimal(item.quantity) * Decimal(item.unit_cost_snapshot))
                            )
                    else:
                        day_missed_sales += 1
                        store_missed += 1

                    if customer_missed_any and sale_lines:
                        day_missed_sales += 1
                        store_missed += 1

                daily_cost = to_money(store.daily_operating_cost)
                store_expense_paid = ZERO
                if daily_cost > ZERO:
                    avail_cash = await FinanceService.get_cash_balance(
                        db, owner_id=owner_id, store_id=store.id
                    )
                    charge = min(avail_cash, daily_cost)
                    if charge > ZERO:
                        await FinanceService.record_operating_expense(
                            db,
                            owner_id=owner_id,
                            store_id=store.id,
                            amount=charge,
                            description=f"Day {day_number} rent & utilities for {store.name}",
                            source="simulation",
                            game_day_id=game_day.id,
                            commit=False,
                        )
                        store_expense_paid = charge
                        day_expenses = to_money(day_expenses + charge)

                store_summaries.append(
                    {
                        "store_id": store.id,
                        "store_name": store.name,
                        "customers": store_customers,
                        "successful_sales": store_sales,
                        "missed_sales": store_missed,
                        "revenue": str(store_revenue),
                        "operating_expense": str(store_expense_paid),
                    }
                )

            game_day.total_customers = day_customers
            game_day.successful_sales = day_successful_sales
            game_day.missed_sales = day_missed_sales
            game_day.total_revenue = day_revenue
            game_day.total_cogs = day_cogs
            game_day.total_operating_expenses = day_expenses
            game_day.summary_json = json.dumps(
                {
                    "stores": store_summaries,
                    "sold_products": dict(sold_by_product),
                    "missed_products": dict(missed_by_product),
                }
            )
            await db.commit()

            if run_automation_daily:
                auto_result = await AutomationService.run_check(
                    db, owner_id=owner_id, game_day_id=game_day.id
                )
                total_auto_triggers += auto_result.executed_count

            await db.refresh(game_day)
            simulated_days.append(cls._day_to_response(game_day))

            total_customers_all += day_customers
            total_sales_all += day_successful_sales
            total_missed_all += day_missed_sales
            total_revenue_all = to_money(total_revenue_all + day_revenue)
            total_expenses_all = to_money(total_expenses_all + day_expenses)

        return SimulationRunResponse(
            days_simulated=len(simulated_days),
            seed_used=seed_used,
            start_day=start_day,
            end_day=state.current_day,
            total_customers=total_customers_all,
            total_successful_sales=total_sales_all,
            total_missed_sales=total_missed_all,
            total_revenue=total_revenue_all,
            total_operating_expenses=total_expenses_all,
            automation_triggers=total_auto_triggers,
            days=simulated_days,
        )
