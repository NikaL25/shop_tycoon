"""AutomationService: auto-reorder rules that execute real purchases via PurchaseService."""

from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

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
from app.services.purchase_service import PurchaseService


class AutomationService:
    """Manages low-stock reorder rules and runs them safely through PurchaseService."""

    @staticmethod
    def _rule_to_response(db: Session, rule: AutomationRule) -> AutomationRuleResponse:
        inv = db.scalar(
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
    def list_rules(
        cls, db: Session, store_id: int | None = None
    ) -> list[AutomationRuleResponse]:
        stmt = select(AutomationRule).options(
            joinedload(AutomationRule.store),
            joinedload(AutomationRule.product),
        )
        if store_id is not None:
            stmt = stmt.where(AutomationRule.store_id == store_id)
        rules = db.scalars(stmt.order_by(AutomationRule.id.desc())).unique().all()
        return [cls._rule_to_response(db, r) for r in rules]

    @classmethod
    def create_rule(
        cls, db: Session, payload: AutomationRuleCreate
    ) -> AutomationRuleResponse:
        if db.get(Store, payload.store_id) is None:
            raise NotFoundError(f"Store #{payload.store_id} was not found.")
        if db.get(Product, payload.product_id) is None:
            raise NotFoundError(f"Product #{payload.product_id} was not found.")

        existing = db.scalar(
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
        db.commit()
        rule = db.scalar(
            select(AutomationRule)
            .options(joinedload(AutomationRule.store), joinedload(AutomationRule.product))
            .where(AutomationRule.id == rule.id)
        )
        return cls._rule_to_response(db, rule)

    @classmethod
    def update_rule(
        cls, db: Session, rule_id: int, payload: AutomationRuleUpdate
    ) -> AutomationRuleResponse:
        rule = db.scalar(
            select(AutomationRule)
            .options(joinedload(AutomationRule.store), joinedload(AutomationRule.product))
            .where(AutomationRule.id == rule_id)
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

        db.commit()
        db.refresh(rule)
        return cls._rule_to_response(db, rule)

    @staticmethod
    def delete_rule(db: Session, rule_id: int) -> None:
        rule = db.get(AutomationRule, rule_id)
        if rule is None:
            raise NotFoundError(f"Automation rule #{rule_id} was not found.")
        db.delete(rule)
        db.commit()

    @classmethod
    def list_logs(
        cls, db: Session, store_id: int | None = None, limit: int = 50
    ) -> list[AutomationLogResponse]:
        stmt = select(AutomationLog).options(
            joinedload(AutomationLog.rule),
            joinedload(AutomationLog.store),
            joinedload(AutomationLog.product),
        )
        if store_id is not None:
            stmt = stmt.where(AutomationLog.store_id == store_id)
        logs = (
            db.scalars(
                stmt.order_by(AutomationLog.created_at.desc(), AutomationLog.id.desc())
                .limit(limit)
            )
            .unique()
            .all()
        )
        return [cls._log_to_response(l) for l in logs]

    @classmethod
    def run_check(
        cls,
        db: Session,
        *,
        store_id: int | None = None,
        game_day_id: int | None = None,
    ) -> AutomationCheckResponse:
        """Evaluate all active rules once per (store, product) and place orders via PurchaseService."""
        stmt = (
            select(AutomationRule)
            .options(
                joinedload(AutomationRule.store),
                joinedload(AutomationRule.product),
            )
            .where(AutomationRule.is_active.is_(True))
        )
        if store_id is not None:
            stmt = stmt.where(AutomationRule.store_id == store_id)
        rules = db.scalars(stmt.order_by(AutomationRule.id.asc())).unique().all()

        # Anti-duplicate trigger guard within a single evaluation pass
        processed_pairs: set[tuple[int, int]] = set()
        executed = 0
        failed = 0
        skipped = 0
        created_log_ids: list[int] = []

        for rule in rules:
            pair = (rule.store_id, rule.product_id)
            if pair in processed_pairs:
                skipped += 1
                continue
            processed_pairs.add(pair)

            if rule.store.status != "active" or not rule.product.is_active:
                skipped += 1
                continue

            inv = db.scalar(
                select(Inventory).where(
                    Inventory.store_id == rule.store_id,
                    Inventory.product_id == rule.product_id,
                )
            )
            current_stock = inv.quantity if inv is not None else 0

            if current_stock >= rule.minimum_quantity:
                skipped += 1
                continue

            est_cost = to_money(
                Decimal(rule.product.base_purchase_price) * rule.reorder_quantity
            )

            try:
                op = PurchaseService.execute_purchase(
                    db,
                    store_id=rule.store_id,
                    supplier_id=rule.product.supplier_id,
                    items=[
                        LineItemInput(
                            product_id=rule.product_id,
                            quantity=rule.reorder_quantity,
                        )
                    ],
                    description=(
                        f"Auto-reorder [{rule.name}]: {rule.reorder_quantity}x "
                        f"{rule.product.name} (stock dropped to {current_stock})"
                    ),
                    source="automation",
                    game_day_id=game_day_id,
                    commit=True,
                )
                log = AutomationLog(
                    rule_id=rule.id,
                    store_id=rule.store_id,
                    product_id=rule.product_id,
                    operation_id=op.id,
                    status="EXECUTED",
                    stock_at_check=current_stock,
                    requested_quantity=rule.reorder_quantity,
                    estimated_cost=op.total_amount,
                    message=(
                        f"Ordered {rule.reorder_quantity}x {rule.product.name} for ${op.total_amount}. "
                        f"Stock increased from {current_stock} to {current_stock + rule.reorder_quantity}."
                    ),
                )
                db.add(log)
                db.commit()
                created_log_ids.append(log.id)
                executed += 1
            except (InsufficientFundsError, AppError) as exc:
                log = AutomationLog(
                    rule_id=rule.id,
                    store_id=rule.store_id,
                    product_id=rule.product_id,
                    operation_id=None,
                    status="FAILED",
                    stock_at_check=current_stock,
                    requested_quantity=rule.reorder_quantity,
                    estimated_cost=est_cost,
                    message=exc.message,
                )
                db.add(log)
                db.commit()
                created_log_ids.append(log.id)
                failed += 1

        logs_out: list[AutomationLogResponse] = []
        if created_log_ids:
            loaded = (
                db.scalars(
                    select(AutomationLog)
                    .options(
                        joinedload(AutomationLog.rule),
                        joinedload(AutomationLog.store),
                        joinedload(AutomationLog.product),
                    )
                    .where(AutomationLog.id.in_(created_log_ids))
                    .order_by(AutomationLog.id.desc())
                )
                .unique()
                .all()
            )
            logs_out = [cls._log_to_response(l) for l in loaded]

        return AutomationCheckResponse(
            checked_rules=len(rules),
            executed_count=executed,
            failed_count=failed,
            skipped_count=skipped,
            logs=logs_out,
        )
