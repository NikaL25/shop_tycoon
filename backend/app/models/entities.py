"""Relational ORM models for Shop Tycoon with multi-user isolation and strict integrity constraints."""

from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Registered player account owning isolated stores, game days, and business progression."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    stores: Mapped[list["Store"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    business_state: Mapped["BusinessState | None"] = relationship(
        back_populates="owner", uselist=False, cascade="all, delete-orphan"
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class RefreshToken(Base):
    """Persisted refresh token metadata enabling revocation and reuse protection."""

    __tablename__ = "refresh_tokens"
    __table_args__ = (
        Index("ix_refresh_tokens_user_revoked", "user_id", "revoked_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    jti: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")


class BusinessState(Base):
    """Per-user business progression state tracking stage and current simulated day."""

    __tablename__ = "business_state"
    __table_args__ = (
        CheckConstraint("current_day >= 0", name="ck_business_state_day_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
        index=True,
    )
    stage: Mapped[str] = mapped_column(String(30), nullable=False, default="kiosk")
    current_day: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unlocked_at_shop: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    unlocked_at_chain: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    owner: Mapped["User | None"] = relationship(back_populates="business_state")


class Store(Base):
    """A physical retail point owned by a specific user."""

    __tablename__ = "stores"
    __table_args__ = (
        CheckConstraint("level >= 1 AND level <= 3", name="ck_stores_level_range"),
        CheckConstraint(
            "initial_capital >= 0", name="ck_stores_initial_capital_nonneg"
        ),
        CheckConstraint(
            "daily_operating_cost >= 0", name="ck_stores_daily_cost_nonneg"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    store_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="kiosk"
    )
    level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    initial_capital: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    daily_operating_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("15.00")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    owner: Mapped["User | None"] = relationship(back_populates="stores")
    inventories: Mapped[list["Inventory"]] = relationship(
        back_populates="store", cascade="all, delete-orphan"
    )
    operations: Mapped[list["Operation"]] = relationship(back_populates="store")
    finance_transactions: Mapped[list["FinanceTransaction"]] = relationship(
        back_populates="store"
    )
    automation_rules: Mapped[list["AutomationRule"]] = relationship(
        back_populates="store", cascade="all, delete-orphan"
    )
    demand_profiles: Mapped[list["DemandProfile"]] = relationship(
        back_populates="store", cascade="all, delete-orphan"
    )


class Supplier(Base):
    """Shared wholesale supplier catalog providing products for store purchases."""

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    category_focus: Mapped[str] = mapped_column(String(60), nullable=False)
    reliability_note: Mapped[str] = mapped_column(
        String(255), nullable=False, default=""
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    products: Mapped[list["Product"]] = relationship(back_populates="supplier")


class Product(Base):
    """Catalog product (owner_id IS NULL = global starter catalog; owner_id = user's custom product)."""

    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint(
            "base_purchase_price > 0", name="ck_products_purchase_price_pos"
        ),
        CheckConstraint("base_selling_price > 0", name="ck_products_selling_price_pos"),
        UniqueConstraint("owner_id", "sku", name="uq_products_owner_sku"),
        UniqueConstraint("owner_id", "name", name="uq_products_owner_name"),
        Index("ix_products_category", "category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    sku: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    icon: Mapped[str] = mapped_column(String(32), nullable=False, default="package")
    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    base_purchase_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    base_selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    supplier: Mapped["Supplier | None"] = relationship(back_populates="products")
    inventories: Mapped[list["Inventory"]] = relationship(back_populates="product")


class Inventory(Base):
    """Current stock level and weighted average cost of one product in one store."""

    __tablename__ = "inventories"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_inventory_store_product"),
        CheckConstraint("quantity >= 0", name="ck_inventory_quantity_nonneg"),
        CheckConstraint("avg_unit_cost >= 0", name="ck_inventory_avg_cost_nonneg"),
        Index("ix_inventories_store_product", "store_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), nullable=False, default=Decimal("0.0000")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    store: Mapped["Store"] = relationship(back_populates="inventories")
    product: Mapped["Product"] = relationship(back_populates="inventories")


class GameDay(Base):
    """Summary record for each simulated business day belonging to a user."""

    __tablename__ = "game_days"
    __table_args__ = (
        UniqueConstraint("owner_id", "day_number", name="uq_game_days_owner_day"),
        CheckConstraint("day_number >= 1", name="ck_game_days_number_pos"),
        CheckConstraint("total_customers >= 0", name="ck_game_days_customers_nonneg"),
        CheckConstraint("successful_sales >= 0", name="ck_game_days_sales_nonneg"),
        CheckConstraint("missed_sales >= 0", name="ck_game_days_missed_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_customers: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    successful_sales: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missed_sales: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_revenue: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    total_cogs: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    total_operating_expenses: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    summary_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    operations: Mapped[list["Operation"]] = relationship(back_populates="game_day")


class Operation(Base):
    """Immutable audit log of every store business event."""

    __tablename__ = "operations"
    __table_args__ = (
        CheckConstraint("total_amount >= 0", name="ck_operations_amount_nonneg"),
        Index("ix_operations_store_created", "store_id", "created_at"),
        Index("ix_operations_type_created", "operation_type", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    game_day_id: Mapped[int | None] = mapped_column(
        ForeignKey("game_days.id", ondelete="SET NULL"), nullable=True, index=True
    )
    supplier_id: Mapped[int | None] = mapped_column(
        ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    operation_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    balance_before: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    store: Mapped["Store"] = relationship(back_populates="operations")
    game_day: Mapped["GameDay | None"] = relationship(back_populates="operations")
    supplier: Mapped["Supplier | None"] = relationship()
    items: Mapped[list["OperationItem"]] = relationship(
        back_populates="operation", cascade="all, delete-orphan"
    )
    finance_transactions: Mapped[list["FinanceTransaction"]] = relationship(
        back_populates="operation"
    )


class OperationItem(Base):
    """Line item belonging to a purchase or sale operation with immutable snapshots."""

    __tablename__ = "operation_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_op_items_qty_pos"),
        CheckConstraint("unit_price >= 0", name="ck_op_items_price_nonneg"),
        CheckConstraint("unit_cost_snapshot >= 0", name="ck_op_items_cost_nonneg"),
        CheckConstraint("total_amount >= 0", name="ck_op_items_total_nonneg"),
        CheckConstraint("stock_before >= 0", name="ck_op_items_stock_before_nonneg"),
        CheckConstraint("stock_after >= 0", name="ck_op_items_stock_after_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    operation_id: Mapped[int] = mapped_column(
        ForeignKey("operations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_cost_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    stock_before: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_after: Mapped[int] = mapped_column(Integer, nullable=False)

    operation: Mapped["Operation"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()


class FinanceTransaction(Base):
    """Signed cash ledger entry forming the single source of truth for cash balance."""

    __tablename__ = "finance_transactions"
    __table_args__ = (
        CheckConstraint("amount != 0", name="ck_fin_tx_amount_nonzero"),
        Index("ix_fin_tx_store_type", "store_id", "transaction_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    operation_id: Mapped[int] = mapped_column(
        ForeignKey("operations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    transaction_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    store: Mapped["Store"] = relationship(back_populates="finance_transactions")
    operation: Mapped["Operation"] = relationship(back_populates="finance_transactions")


class AutomationRule(Base):
    """Automatic reorder rule: when stock < minimum_quantity, order reorder_quantity units."""

    __tablename__ = "automation_rules"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_automation_store_product"),
        CheckConstraint("minimum_quantity >= 0", name="ck_auto_min_qty_nonneg"),
        CheckConstraint("reorder_quantity > 0", name="ck_auto_reorder_qty_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    minimum_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    store: Mapped["Store"] = relationship(back_populates="automation_rules")
    product: Mapped["Product"] = relationship()
    logs: Mapped[list["AutomationLog"]] = relationship(
        back_populates="rule", cascade="all, delete-orphan"
    )


class AutomationLog(Base):
    """Execution audit log for automation checks (EXECUTED, FAILED, SKIPPED)."""

    __tablename__ = "automation_logs"
    __table_args__ = (
        CheckConstraint("stock_at_check >= 0", name="ck_auto_log_stock_nonneg"),
        CheckConstraint("requested_quantity > 0", name="ck_auto_log_req_pos"),
        CheckConstraint("estimated_cost >= 0", name="ck_auto_log_cost_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(
        ForeignKey("automation_rules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    operation_id: Mapped[int | None] = mapped_column(
        ForeignKey("operations.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    stock_at_check: Mapped[int] = mapped_column(Integer, nullable=False)
    requested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    rule: Mapped["AutomationRule"] = relationship(back_populates="logs")
    store: Mapped["Store"] = relationship()
    product: Mapped["Product"] = relationship()


class DemandProfile(Base):
    """Per-store, per-product daily demand forecast updated via exponential smoothing."""

    __tablename__ = "demand_profiles"
    __table_args__ = (
        UniqueConstraint("store_id", "product_id", name="uq_demand_store_product"),
        CheckConstraint("base_demand > 0", name="ck_demand_base_pos"),
        CheckConstraint("current_demand > 0", name="ck_demand_current_pos"),
        CheckConstraint(
            "adaptation_factor > 0 AND adaptation_factor <= 1",
            name="ck_demand_alpha_range",
        ),
        CheckConstraint("min_demand > 0", name="ck_demand_min_pos"),
        CheckConstraint("max_demand >= min_demand", name="ck_demand_max_ge_min"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    base_demand: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    current_demand: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    adaptation_factor: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), nullable=False, default=Decimal("0.30")
    )
    min_demand: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), nullable=False, default=Decimal("0.50")
    )
    max_demand: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), nullable=False, default=Decimal("40.00")
    )
    last_adapted_day: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    store: Mapped["Store"] = relationship(back_populates="demand_profiles")
    product: Mapped["Product"] = relationship()


class DemandAdaptationLog(Base):
    """Historical record of each demand forecast update or reset."""

    __tablename__ = "demand_adaptation_logs"
    __table_args__ = (
        CheckConstraint("previous_demand >= 0", name="ck_dem_log_prev_nonneg"),
        CheckConstraint("actual_demand >= 0", name="ck_dem_log_actual_nonneg"),
        CheckConstraint("new_demand > 0", name="ck_dem_log_new_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_demand: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    actual_demand: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    new_demand: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    adaptation_factor: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    period_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    reason: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    store: Mapped["Store"] = relationship()
    product: Mapped["Product"] = relationship()
