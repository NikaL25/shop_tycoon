"""Async ProgressionService: per-user business growth from Street Stall -> Neighborhood Shop -> Retail Chain."""

from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO, to_money
from app.core.exceptions import BusinessRuleError
from app.models import BusinessState, Inventory, Store
from app.schemas.gameplay import (
    NetworkAnalyticsResponse,
    ProgressionCondition,
    ProgressionStageInfo,
    ProgressionStatusResponse,
    StoreNetworkRow,
)
from app.services.finance_service import FinanceService


STAGE_ORDER = ["kiosk", "shop", "chain"]

STAGE_META = {
    "kiosk": {
        "title": "Street Stall",
        "subtitle": "Small corner booth with loyal daily walkers",
        "max_stores": 1,
        "perks": [
            "Manage your first street stall and starter catalog",
            "Receive wholesale deliveries and make direct sales",
            "Simulate daily traffic and track clean accounting",
        ],
    },
    "shop": {
        "title": "Neighborhood Shop",
        "subtitle": "Spacious indoor store with dedicated product aisles",
        "max_stores": 1,
        "perks": [
            "Upgrades your main store to Level 2 indoor layout",
            "+35% daily customer foot traffic",
            "Higher daily sales potential and stronger brand reputation",
        ],
    },
    "chain": {
        "title": "Retail Chain",
        "subtitle": "Multi-store retail empire with independent branches",
        "max_stores": 5,
        "perks": [
            "Open up to 5 independent store branches",
            "Each store has its own inventory, ledger, automation, and demand profile",
            "+55% branch traffic and full Network Analytics view",
        ],
    },
}

SHOP_TARGETS = {
    "revenue": Decimal("400.00"),
    "sales_count": 15,
    "net_profit": Decimal("100.00"),
    "cash_balance": Decimal("500.00"),
    "days": 3,
}

CHAIN_TARGETS = {
    "revenue": Decimal("1200.00"),
    "sales_count": 45,
    "net_profit": Decimal("320.00"),
    "cash_balance": Decimal("900.00"),
    "days": 7,
}


def _pct(current: Decimal | int, target: Decimal | int) -> int:
    if Decimal(target) <= ZERO:
        return 100
    ratio = (Decimal(current) / Decimal(target)) * Decimal("100")
    return max(0, min(100, int(ratio)))


class ProgressionService:
    """Tracks per-user business milestones, unlocks stages, and aggregates multi-store analytics."""

    @staticmethod
    def _build_conditions(
        targets: dict,
        *,
        revenue: Decimal,
        sales_count: int,
        net_profit: Decimal,
        cash_balance: Decimal,
        days: int,
    ) -> list[ProgressionCondition]:
        return [
            ProgressionCondition(
                key="revenue",
                label="Total Revenue",
                current_value=f"${revenue}",
                target_value=f"${targets['revenue']}",
                progress_percent=_pct(revenue, targets["revenue"]),
                met=(revenue >= targets["revenue"]),
            ),
            ProgressionCondition(
                key="sales_count",
                label="Completed Sales",
                current_value=str(sales_count),
                target_value=str(targets["sales_count"]),
                progress_percent=_pct(sales_count, targets["sales_count"]),
                met=(sales_count >= targets["sales_count"]),
            ),
            ProgressionCondition(
                key="net_profit",
                label="Net Profit",
                current_value=f"${net_profit}",
                target_value=f"${targets['net_profit']}",
                progress_percent=_pct(max(ZERO, net_profit), targets["net_profit"]),
                met=(net_profit >= targets["net_profit"]),
            ),
            ProgressionCondition(
                key="cash_balance",
                label="Available Cash",
                current_value=f"${cash_balance}",
                target_value=f"${targets['cash_balance']}",
                progress_percent=_pct(cash_balance, targets["cash_balance"]),
                met=(cash_balance >= targets["cash_balance"]),
            ),
            ProgressionCondition(
                key="days",
                label="Game Days Operated",
                current_value=f"{days} days",
                target_value=f"{targets['days']} days",
                progress_percent=_pct(days, targets["days"]),
                met=(days >= targets["days"]),
            ),
        ]

    @classmethod
    async def get_status(
        cls, db: AsyncSession, *, owner_id: int
    ) -> ProgressionStatusResponse:
        state = await db.scalar(
            select(BusinessState).where(BusinessState.owner_id == owner_id)
        )
        if state is None:
            state = BusinessState(owner_id=owner_id, stage="kiosk", current_day=0)
            db.add(state)
            await db.commit()

        summary = await FinanceService.get_summary(db, owner_id=owner_id, store_id=None)
        stores_count = int(
            await db.scalar(
                select(func.count(Store.id)).where(Store.owner_id == owner_id)
            )
            or 0
        )
        stage_idx = STAGE_ORDER.index(state.stage) if state.stage in STAGE_ORDER else 0

        shop_conds = cls._build_conditions(
            SHOP_TARGETS,
            revenue=summary.revenue,
            sales_count=summary.total_sales_count,
            net_profit=summary.net_profit,
            cash_balance=summary.cash_balance,
            days=state.current_day,
        )
        chain_conds = cls._build_conditions(
            CHAIN_TARGETS,
            revenue=summary.revenue,
            sales_count=summary.total_sales_count,
            net_profit=summary.net_profit,
            cash_balance=summary.cash_balance,
            days=state.current_day,
        )

        stages = [
            ProgressionStageInfo(
                stage="kiosk",
                title=STAGE_META["kiosk"]["title"],
                subtitle=STAGE_META["kiosk"]["subtitle"],
                unlocked=True,
                is_current=(state.stage == "kiosk"),
                perks=STAGE_META["kiosk"]["perks"],
                conditions=[],
            ),
            ProgressionStageInfo(
                stage="shop",
                title=STAGE_META["shop"]["title"],
                subtitle=STAGE_META["shop"]["subtitle"],
                unlocked=(stage_idx >= 1),
                is_current=(state.stage == "shop"),
                perks=STAGE_META["shop"]["perks"],
                conditions=shop_conds,
            ),
            ProgressionStageInfo(
                stage="chain",
                title=STAGE_META["chain"]["title"],
                subtitle=STAGE_META["chain"]["subtitle"],
                unlocked=(stage_idx >= 2),
                is_current=(state.stage == "chain"),
                perks=STAGE_META["chain"]["perks"],
                conditions=chain_conds,
            ),
        ]

        next_stage: str | None = None
        next_stage_title: str | None = None
        can_upgrade = False

        if state.stage == "kiosk":
            next_stage = "shop"
            next_stage_title = STAGE_META["shop"]["title"]
            can_upgrade = all(c.met for c in shop_conds)
        elif state.stage == "shop":
            next_stage = "chain"
            next_stage_title = STAGE_META["chain"]["title"]
            can_upgrade = all(c.met for c in chain_conds)

        max_stores = STAGE_META[state.stage]["max_stores"]
        can_open_new_store = state.stage == "chain" and stores_count < max_stores

        return ProgressionStatusResponse(
            current_stage=state.stage,
            current_stage_title=STAGE_META[state.stage]["title"],
            current_day=state.current_day,
            stores_count=stores_count,
            can_upgrade=can_upgrade,
            next_stage=next_stage,
            next_stage_title=next_stage_title,
            can_open_new_store=can_open_new_store,
            max_stores_allowed=max_stores,
            stages=stages,
        )

    @classmethod
    async def upgrade_stage(
        cls, db: AsyncSession, *, owner_id: int
    ) -> ProgressionStatusResponse:
        status_info = await cls.get_status(db, owner_id=owner_id)
        if status_info.next_stage is None:
            raise BusinessRuleError(
                "You have already reached the highest business stage (Retail Chain)."
            )
        if not status_info.can_upgrade:
            next_stage_obj = next(
                s for s in status_info.stages if s.stage == status_info.next_stage
            )
            unmet = [c.label for c in next_stage_obj.conditions if not c.met]
            raise BusinessRuleError(
                f"Cannot upgrade to {status_info.next_stage_title} yet. "
                f"Still needed: {', '.join(unmet)}."
            )

        state = await db.scalar(
            select(BusinessState).where(BusinessState.owner_id == owner_id)
        )
        assert state is not None
        now = datetime.now(timezone.utc)

        first_store = await db.scalar(
            select(Store)
            .where(Store.owner_id == owner_id)
            .order_by(Store.id.asc())
            .limit(1)
        )
        if status_info.next_stage == "shop":
            state.stage = "shop"
            state.unlocked_at_shop = now
            if first_store:
                first_store.store_type = "shop"
                first_store.level = 2
                first_store.daily_operating_cost = Decimal("30.00")
        elif status_info.next_stage == "chain":
            state.stage = "chain"
            state.unlocked_at_chain = now
            if first_store:
                first_store.store_type = "chain_branch"
                first_store.level = 3
                first_store.daily_operating_cost = Decimal("45.00")

        await db.commit()
        return await cls.get_status(db, owner_id=owner_id)

    @staticmethod
    async def get_network_analytics(
        db: AsyncSession, *, owner_id: int
    ) -> NetworkAnalyticsResponse:
        stores = (
            await db.scalars(
                select(Store)
                .where(Store.owner_id == owner_id)
                .order_by(Store.id.asc())
            )
        ).all()
        rows: list[StoreNetworkRow] = []

        total_cash = ZERO
        total_rev = ZERO
        total_np = ZERO
        total_inv = ZERO
        total_withdrawals = ZERO

        for store in stores:
            s = await FinanceService.get_summary(
                db, owner_id=owner_id, store_id=store.id
            )
            units = int(
                await db.scalar(
                    select(func.coalesce(func.sum(Inventory.quantity), 0)).where(
                        Inventory.store_id == store.id
                    )
                )
                or 0
            )
            rows.append(
                StoreNetworkRow(
                    store_id=store.id,
                    store_name=store.name,
                    store_type=store.store_type,
                    level=store.level,
                    status=store.status,
                    cash_balance=s.cash_balance,
                    revenue=s.revenue,
                    cogs=s.cogs,
                    operating_expenses=s.operating_expenses,
                    net_profit=s.net_profit,
                    inventory_value=s.inventory_value,
                    owner_withdrawals=s.owner_withdrawals,
                    units_in_stock=units,
                    sales_count=s.total_sales_count,
                )
            )
            total_cash = to_money(total_cash + s.cash_balance)
            total_rev = to_money(total_rev + s.revenue)
            total_np = to_money(total_np + s.net_profit)
            total_inv = to_money(total_inv + s.inventory_value)
            total_withdrawals = to_money(total_withdrawals + s.owner_withdrawals)

        return NetworkAnalyticsResponse(
            total_stores=len(rows),
            total_cash_balance=total_cash,
            total_revenue=total_rev,
            total_net_profit=total_np,
            total_inventory_value=total_inv,
            total_owner_withdrawals=total_withdrawals,
            stores=rows,
        )
