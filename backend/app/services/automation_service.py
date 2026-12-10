"""Async AutomationService: per-user auto-reorder rules executing via PurchaseService."""

from decimal import Decimal
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.decimal_utils import to_money
from app.core.exceptions import AppError, BusinessRuleError, InsufficientFundsError, NotFoundError
from app.models import AutomationLog, AutomationRule, Inventory, Product, Store
from app.schemas.gameplay import (
    AutomationCheckResponse,
    AutomationLogResponse,
    AutomationRuleCreate,
    AutomationRuleResponse,
    AutomationRuleUpdate,
)
from app.schemas.operations import LineItemInput
from app.services.finance_service import FinanceService
from app.services.purchase_service import PurchaseService


class AutomationService:
    """Manages low-stock reorder rules strictly isolated per user."""

    @staticmethod
    async def _rule_to_response(
        db: AsyncSession, rule: AutomationRule
    ) -> AutomationRuleResponse:
        inv = await db.scalar(
            select(Inventory).where(
                Inventory.store_id == rule.store_id,
                Inventory.product_id == rule.product_id,
            )
        )
        current_stock = inv.quantity if inv is not None else 0
        unit_price = to_money(rule.product.base_purchase_price)
        est_cost = to_money(unit_price * rule.reorder_quantity)
        return AutomationRuleResponse(
            id=rule.id,
            name=rule.name,
            store_id=rule.store_id,
            store_name=rule.store.name,
            product_id=rule.product_id,
            product_name=rule.product.name,
            product_sku=rule.product.sku,
            current_stock=current_stock,
            minimum_quantity=rule.minimum_quantity,
            reorder_quantity=rule.reorder_quantity,
            estimated_order_cost=est_cost,
            is_active=rule.is_active,
            needs_reorder=(current_stock < rule.minimum_quantity),
            created_at=rule.created_at,
            updated_at=rule.updated_at,
        )

    @staticmethod
    def _log_to_response(log: AutomationLog) -> AutomationLogResponse:
        return AutomationLogResponse(
            id=log.id,
            rule_id=log.rule_id,
            rule_name=log.rule.name if log.rule else f"Rule #{log.rule_id}",
            store_id=log.store_id,
            store_name=log.store.name if log.store else f"Store #{log.store_id}",
            product_id=log.product_id,
            product_name=log.product.name if log.product else f"Product #{log.product_id}",
            operation_id=log.operation_id,
            status=log.status,
            stock_at_check=log.stock_at_check,
            requested_quantity=log.requested_quantity,
            estimated_cost=to_money(log.estimated_cost),
            message=log.message,
            created_at=log.created_at,
        )

    @classmethod
    async def list_rules(
        cls, db: AsyncSession, *, owner_id: int, store_id: int | None = None
    ) -> list[AutomationRuleResponse]:
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(AutomationRule)
            .join(Store, AutomationRule.store_id == Store.id)
            .options(joinedload(AutomationRule.store), joinedload(AutomationRule.product))
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            stmt = stmt.where(AutomationRule.store_id == store_id)
        rules = (
            await db.scalars(stmt.order_by(AutomationRule.id.desc()))
        ).unique().all()
        return [await cls._rule_to_response(db, r) for r in rules]

    @classmethod
    async def create_rule(
        cls, db: AsyncSession, *, owner_id: int, payload: AutomationRuleCreate
    ) -> AutomationRuleResponse:
        await FinanceService._assert_user_store(
            db, owner_id=owner_id, store_id=payload.store_id
        )
        prod = await db.scalar(
            select(Product).where(
                Product.id == payload.product_id,
                or_(Product.owner_id.is_(None), Product.owner_id == owner_id),
            )
        )
        if prod is None:
            raise NotFoundError(f"Product #{payload.product_id} was not found.")

        existing = await db.scalar(
            select(AutomationRule).where(
                AutomationRule.store_id == payload.store_id,
                AutomationRule.product_id == payload.product_id,
            )
        )
        if existing is not None:
            raise BusinessRuleError(
                "An automation rule already exists for this product in this store. Edit the existing rule instead."
            )

        rule = AutomationRule(
            name=payload.name.strip(),
            store_id=payload.store_id,
            product_id=payload.product_id,
            minimum_quantity=payload.minimum_quantity,
            reorder_quantity=payload.reorder_quantity,
            is_active=payload.is_active,
        )
        db.add(rule)
        await db.commit()
        rule = await db.scalar(
            select(AutomationRule)
            .options(joinedload(AutomationRule.store), joinedload(AutomationRule.product))
            .where(AutomationRule.id == rule.id)
        )
        return await cls._rule_to_response(db, rule)

    @classmethod
    async def update_rule(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        rule_id: int,
        payload: AutomationRuleUpdate,
    ) -> AutomationRuleResponse:
        rule = await db.scalar(
            select(AutomationRule)
            .join(Store, AutomationRule.store_id == Store.id)
            .options(joinedload(AutomationRule.store), joinedload(AutomationRule.product))
            .where(AutomationRule.id == rule_id, Store.owner_id == owner_id)
        )
        if rule is None:
            raise NotFoundError(f"Automation rule #{rule_id} was not found.")

        if payload.name is not None:
            rule.name = payload.name.strip()
        if payload.minimum_quantity is not None:
            rule.minimum_quantity = payload.minimum_quantity
        if payload.reorder_quantity is not None:
            rule.reorder_quantity = payload.reorder_quantity
        if payload.is_active is not None:
            rule.is_active = payload.is_active

        await db.commit()
        await db.refresh(rule)
        return await cls._rule_to_response(db, rule)

    @staticmethod
    async def delete_rule(db: AsyncSession, *, owner_id: int, rule_id: int) -> None:
        rule = await db.scalar(
            select(AutomationRule)
            .join(Store, AutomationRule.store_id == Store.id)
            .where(AutomationRule.id == rule_id, Store.owner_id == owner_id)
        )
        if rule is None:
            raise NotFoundError(f"Automation rule #{rule_id} was not found.")
        await db.delete(rule)
        await db.commit()

    @classmethod
    async def list_logs(
        cls, db: AsyncSession, *, owner_id: int, store_id: int | None = None, limit: int = 50
    ) -> list[AutomationLogResponse]:
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(AutomationLog)
            .join(Store, AutomationLog.store_id == Store.id)
            .options(
                joinedload(AutomationLog.rule),
                joinedload(AutomationLog.store),
                joinedload(AutomationLog.product),
            )
            .where(Store.owner_id == owner_id)
        )
        if store_id is not None:
            stmt = stmt.where(AutomationLog.store_id == store_id)
        logs = (
            await db.scalars(
                stmt.order_by(AutomationLog.created_at.desc(), AutomationLog.id.desc())
                .limit(limit)
            )
        ).unique().all()
        return [cls._log_to_response(l) for l in logs]

    @classmethod
    async def run_check(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int | None = None,
        game_day_id: int | None = None,
    ) -> AutomationCheckResponse:
        """Evaluate active rules for this user once per (store, product) via PurchaseService."""
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(AutomationRule)
            .join(Store, AutomationRule.store_id == Store.id)
            .options(
                joinedload(AutomationRule.store),
                joinedload(AutomationRule.product),
            )
            .where(Store.owner_id == owner_id, AutomationRule.is_active.is_(True))
        )
        if store_id is not None:
            stmt = stmt.where(AutomationRule.store_id == store_id)
        rules = (
            await db.scalars(stmt.order_by(AutomationRule.id.asc()))
        ).unique().all()

        # Snapshot rule fields upfront so subsequent commits/rollbacks cannot expire attributes
        rule_snapshots = [
            {
                "id": r.id,
                "name": r.name,
                "store_id": r.store_id,
                "store_status": r.store.status,
                "product_id": r.product_id,
                "product_name": r.product.name,
                "product_active": r.product.is_active,
                "supplier_id": r.product.supplier_id,
                "purchase_price": Decimal(r.product.base_purchase_price),
                "minimum_quantity": r.minimum_quantity,
                "reorder_quantity": r.reorder_quantity,
            }
            for r in rules
        ]

        processed_pairs: set[tuple[int, int]] = set()
        executed = 0
        failed = 0
        skipped = 0
        created_log_ids: list[int] = []

        for rule in rule_snapshots:
            pair = (rule["store_id"], rule["product_id"])
            if pair in processed_pairs:
                skipped += 1
                continue
            processed_pairs.add(pair)

            if rule["store_status"] != "active" or not rule["product_active"]:
                skipped += 1
                continue

            inv = await db.scalar(
                select(Inventory).where(
                    Inventory.store_id == rule["store_id"],
                    Inventory.product_id == rule["product_id"],
                )
            )
            current_stock = inv.quantity if inv is not None else 0

            if current_stock >= rule["minimum_quantity"]:
                skipped += 1
                continue

            est_cost = to_money(rule["purchase_price"] * rule["reorder_quantity"])

            try:
                async with db.begin_nested():
                    op = await PurchaseService.execute_purchase(
                        db,
                        owner_id=owner_id,
                        store_id=rule["store_id"],
                        supplier_id=rule["supplier_id"],
                        items=[
                            LineItemInput(
                                product_id=rule["product_id"],
                                quantity=rule["reorder_quantity"],
                            )
                        ],
                        description=(
                            f"Auto-reorder [{rule['name']}]: {rule['reorder_quantity']}x "
                            f"{rule['product_name']} (stock dropped to {current_stock})"
                        ),
                        source="automation",
                        game_day_id=game_day_id,
                        commit=False,
                    )
                    log = AutomationLog(
                        rule_id=rule["id"],
                        store_id=rule["store_id"],
                        product_id=rule["product_id"],
                        operation_id=op.id,
                        status="EXECUTED",
                        stock_at_check=current_stock,
                        requested_quantity=rule["reorder_quantity"],
                        estimated_cost=op.total_amount,
                        message=(
                            f"Ordered {rule['reorder_quantity']}x {rule['product_name']} for ${op.total_amount}. "
                            f"Stock increased from {current_stock} to {current_stock + rule['reorder_quantity']}."
                        ),
                    )
                    db.add(log)
                    await db.flush()
                    log_id = log.id
                await db.commit()
                created_log_ids.append(log_id)
                executed += 1
            except (InsufficientFundsError, AppError) as exc:
                log = AutomationLog(
                    rule_id=rule["id"],
                    store_id=rule["store_id"],
                    product_id=rule["product_id"],
                    operation_id=None,
                    status="FAILED",
                    stock_at_check=current_stock,
                    requested_quantity=rule["reorder_quantity"],
                    estimated_cost=est_cost,
                    message=exc.message,
                )
                db.add(log)
                await db.commit()
                created_log_ids.append(log.id)
                failed += 1

        logs_out: list[AutomationLogResponse] = []
        if created_log_ids:
            loaded = (
                await db.scalars(
                    select(AutomationLog)
                    .options(
                        joinedload(AutomationLog.rule),
                        joinedload(AutomationLog.store),
                        joinedload(AutomationLog.product),
                    )
                    .where(AutomationLog.id.in_(created_log_ids))
                    .order_by(AutomationLog.id.desc())
                )
            ).unique().all()
            logs_out = [cls._log_to_response(l) for l in loaded]

        return AutomationCheckResponse(
            checked_rules=len(rules),
            executed_count=executed,
            failed_count=failed,
            skipped_count=skipped,
            logs=logs_out,
        )
