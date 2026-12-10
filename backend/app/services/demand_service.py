"""Async DemandAdaptationService: per-user exponential smoothing demand forecasting."""

from decimal import Decimal
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.config import settings
from app.core.decimal_utils import ZERO, to_demand, to_money
from app.core.exceptions import AppError
from app.models import (
    BusinessState,
    DemandAdaptationLog,
    DemandProfile,
    GameDay,
    Operation,
    OperationItem,
    Store,
)
from app.schemas.gameplay import (
    DemandAdaptResponse,
    DemandAdaptationLogResponse,
    DemandProfileResponse,
    DemandResetResponse,
)
from app.services.finance_service import FinanceService


class DemandAdaptationService:
    """
    Adapts product demand forecasts using Exponential Smoothing:
        D_new = alpha * A + (1 - alpha) * D_old
    Strictly isolated per user; past sales and operations are never modified.
    """

    ALGORITHM_EXPLANATION = (
        "Forecasts are updated using Exponential Smoothing: "
        "D_new = alpha * A + (1 - alpha) * D_old, where A is average actual daily units sold, "
        "D_old is the previous forecast, and alpha controls how fast the forecast reacts. "
        "This is a classic statistical formula (not an AI model) and only affects future simulated days."
    )

    @staticmethod
    def _profile_to_response(p: DemandProfile) -> DemandProfileResponse:
        base = to_demand(p.base_demand)
        curr = to_demand(p.current_demand)
        pct = to_money(((curr - base) / base) * Decimal("100")) if base > ZERO else ZERO
        return DemandProfileResponse(
            id=p.id,
            store_id=p.store_id,
            store_name=p.store.name,
            product_id=p.product_id,
            product_name=p.product.name,
            product_category=p.product.category,
            base_demand=base,
            current_demand=curr,
            adaptation_factor=to_demand(p.adaptation_factor),
            min_demand=to_demand(p.min_demand),
            max_demand=to_demand(p.max_demand),
            last_adapted_day=p.last_adapted_day,
            change_vs_base_percent=pct,
            updated_at=p.updated_at,
        )

    @staticmethod
    def _log_to_response(log: DemandAdaptationLog) -> DemandAdaptationLogResponse:
        return DemandAdaptationLogResponse(
            id=log.id,
            store_id=log.store_id,
            store_name=log.store.name,
            product_id=log.product_id,
            product_name=log.product.name,
            previous_demand=to_demand(log.previous_demand),
            actual_demand=to_demand(log.actual_demand),
            new_demand=to_demand(log.new_demand),
            adaptation_factor=to_demand(log.adaptation_factor),
            period_days=log.period_days,
            reason=log.reason,
            created_at=log.created_at,
        )

    @classmethod
    async def list_profiles(
        cls, db: AsyncSession, *, owner_id: int, store_id: int | None = None
    ) -> list[DemandProfileResponse]:
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(DemandProfile)
            .join(Store, DemandProfile.store_id == Store.id)
            .options(joinedload(DemandProfile.store), joinedload(DemandProfile.product))
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            stmt = stmt.where(DemandProfile.store_id == store_id)
        rows = (
            await db.scalars(
                stmt.order_by(DemandProfile.store_id.asc(), DemandProfile.product_id.asc())
            )
        ).unique().all()
        return [cls._profile_to_response(p) for p in rows]

    @classmethod
    async def list_logs(
        cls, db: AsyncSession, *, owner_id: int, store_id: int | None = None, limit: int = 60
    ) -> list[DemandAdaptationLogResponse]:
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(DemandAdaptationLog)
            .join(Store, DemandAdaptationLog.store_id == Store.id)
            .options(
                joinedload(DemandAdaptationLog.store),
                joinedload(DemandAdaptationLog.product),
            )
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            stmt = stmt.where(DemandAdaptationLog.store_id == store_id)
        rows = (
            await db.scalars(
                stmt.order_by(
                    DemandAdaptationLog.created_at.desc(),
                    DemandAdaptationLog.id.desc(),
                ).limit(limit)
            )
        ).unique().all()
        return [cls._log_to_response(l) for l in rows]

    @classmethod
    async def adapt_demand(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int | None = None,
        alpha: Decimal | None = None,
        lookback_days: int = 5,
    ) -> DemandAdaptResponse:
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        recent_days = (
            await db.scalars(
                select(GameDay)
                .where(GameDay.owner_id == owner_id)
                .order_by(GameDay.day_number.desc())
                .limit(lookback_days)
            )
        ).all()

        has_any_sales = (
            await db.scalar(
                select(func.count(Operation.id))
                .join(Store, Operation.store_id == Store.id)
                .where(Store.owner_id == owner_id, Operation.operation_type == "sale")
            )
            or 0
        ) > 0

        if not recent_days and not has_any_sales:
            raise AppError(
                "No sales history found yet. Complete at least one sale or simulate a game day before adapting demand."
            )

        day_ids = [d.id for d in recent_days]
        period_days = len(recent_days) if recent_days else 1

        state = await db.scalar(
            select(BusinessState).where(BusinessState.owner_id == owner_id)
        )
        current_day = state.current_day if state else period_days

        alpha_used = (
            to_demand(alpha) if alpha is not None else settings.default_adaptation_alpha
        )

        profile_stmt = (
            select(DemandProfile)
            .join(Store, DemandProfile.store_id == Store.id)
            .options(joinedload(DemandProfile.store), joinedload(DemandProfile.product))
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            profile_stmt = profile_stmt.where(DemandProfile.store_id == store_id)
        profiles = (await db.scalars(profile_stmt)).unique().all()

        created_log_ids: list[int] = []

        for profile in profiles:
            sold_stmt = (
                select(func.coalesce(func.sum(OperationItem.quantity), 0))
                .join(Operation, OperationItem.operation_id == Operation.id)
                .where(
                    Operation.operation_type == "sale",
                    Operation.store_id == profile.store_id,
                    OperationItem.product_id == profile.product_id,
                )
            )
            if day_ids:
                sold_stmt = sold_stmt.where(Operation.game_day_id.in_(day_ids))

            total_sold = int(await db.scalar(sold_stmt) or 0)
            actual_daily = to_demand(Decimal(total_sold) / Decimal(period_days))
            d_old = to_demand(profile.current_demand)

            raw_new = (alpha_used * actual_daily) + (
                (Decimal("1.00") - alpha_used) * d_old
            )
            clamped_new = max(
                to_demand(profile.min_demand),
                min(to_demand(profile.max_demand), to_demand(raw_new)),
            )

            if actual_daily > d_old:
                direction = "higher than"
                action = "Increased"
            elif actual_daily < d_old:
                direction = "lower than"
                action = "Lowered"
            else:
                direction = "equal to"
                action = "Kept"

            reason = (
                f"Actual sales ({actual_daily}/day over {period_days} day(s)) were {direction} "
                f"previous forecast ({d_old}/day). {action} forecast to {clamped_new}/day "
                f"using alpha={alpha_used}."
            )

            profile.current_demand = clamped_new
            profile.adaptation_factor = alpha_used
            profile.last_adapted_day = current_day

            log = DemandAdaptationLog(
                store_id=profile.store_id,
                product_id=profile.product_id,
                previous_demand=d_old,
                actual_demand=actual_daily,
                new_demand=clamped_new,
                adaptation_factor=alpha_used,
                period_days=period_days,
                reason=reason,
            )
            db.add(log)
            await db.flush()
            created_log_ids.append(log.id)

        await db.commit()

        loaded_logs = (
            (
                await db.scalars(
                    select(DemandAdaptationLog)
                    .options(
                        joinedload(DemandAdaptationLog.store),
                        joinedload(DemandAdaptationLog.product),
                    )
                    .where(DemandAdaptationLog.id.in_(created_log_ids))
                    .order_by(DemandAdaptationLog.id.desc())
                )
            )
            .unique()
            .all()
            if created_log_ids
            else []
        )

        return DemandAdaptResponse(
            adapted_count=len(profiles),
            lookback_days=period_days,
            alpha_used=alpha_used,
            algorithm_note=cls.ALGORITHM_EXPLANATION,
            logs=[cls._log_to_response(l) for l in loaded_logs],
        )

    @classmethod
    async def reset_demand(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int | None = None,
        product_id: int | None = None,
    ) -> DemandResetResponse:
        """Reset forecasts to base_demand without deleting historical sales or adaptation logs."""
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(DemandProfile)
            .join(Store, DemandProfile.store_id == Store.id)
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            stmt = stmt.where(DemandProfile.store_id == store_id)
        if product_id is not None:
            stmt = stmt.where(DemandProfile.product_id == product_id)
        profiles = (await db.scalars(stmt)).all()

        for profile in profiles:
            prev = to_demand(profile.current_demand)
            base = to_demand(profile.base_demand)
            profile.current_demand = base
            profile.adaptation_factor = settings.default_adaptation_alpha
            db.add(
                DemandAdaptationLog(
                    store_id=profile.store_id,
                    product_id=profile.product_id,
                    previous_demand=prev,
                    actual_demand=ZERO,
                    new_demand=base,
                    adaptation_factor=settings.default_adaptation_alpha,
                    period_days=0,
                    reason="Forecast parameters manually reset to baseline demand. Past operations were preserved.",
                )
            )

        await db.commit()
        return DemandResetResponse(
            reset_count=len(profiles),
            message=(
                f"Reset {len(profiles)} demand profile(s) back to baseline values. "
                "All sales, operations, and adaptation history remain untouched."
            ),
        )
