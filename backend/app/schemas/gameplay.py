"""Schemas for simulation, automation, demand adaptation, and progression."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


# --- Simulation ---
class SimulationRunRequest(BaseModel):
    days: int = Field(default=1, ge=1, le=30)
    seed: int | None = Field(default=None, ge=0, le=2_147_483_647)
    run_automation_daily: bool = Field(
        default=True,
        description="Whether active automation rules should run at the end of each simulated day.",
    )


class GameDayResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    day_number: int
    seed: int | None
    total_customers: int
    successful_sales: int
    missed_sales: int
    total_revenue: Decimal
    total_cogs: Decimal
    total_operating_expenses: Decimal
    net_profit: Decimal = Decimal("0.00")
    details: dict[str, Any] = {}
    created_at: datetime


class SimulationRunResponse(BaseModel):
    days_simulated: int
    seed_used: int
    start_day: int
    end_day: int
    total_customers: int
    total_successful_sales: int
    total_missed_sales: int
    total_revenue: Decimal
    total_operating_expenses: Decimal
    automation_triggers: int
    days: list[GameDayResponse]


# --- Automation ---
class AutomationRuleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    store_id: int = Field(..., gt=0)
    product_id: int = Field(..., gt=0)
    minimum_quantity: int = Field(..., ge=0, le=5000)
    reorder_quantity: int = Field(..., gt=0, le=5000)
    is_active: bool = True


class AutomationRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    minimum_quantity: int | None = Field(default=None, ge=0, le=5000)
    reorder_quantity: int | None = Field(default=None, gt=0, le=5000)
    is_active: bool | None = None


class AutomationRuleResponse(BaseModel):
    id: int
    name: str
    store_id: int
    store_name: str
    product_id: int
    product_name: str
    product_sku: str
    current_stock: int
    minimum_quantity: int
    reorder_quantity: int
    estimated_order_cost: Decimal
    is_active: bool
    needs_reorder: bool
    created_at: datetime
    updated_at: datetime


class AutomationLogResponse(BaseModel):
    id: int
    rule_id: int
    rule_name: str
    store_id: int
    store_name: str
    product_id: int
    product_name: str
    operation_id: int | None
    status: str
    stock_at_check: int
    requested_quantity: int
    estimated_cost: Decimal
    message: str
    created_at: datetime


class AutomationCheckResponse(BaseModel):
    checked_rules: int
    executed_count: int
    failed_count: int
    skipped_count: int
    logs: list[AutomationLogResponse]


# --- Demand Adaptation ---
class DemandProfileResponse(BaseModel):
    id: int
    store_id: int
    store_name: str
    product_id: int
    product_name: str
    product_category: str
    base_demand: Decimal
    current_demand: Decimal
    adaptation_factor: Decimal
    min_demand: Decimal
    max_demand: Decimal
    last_adapted_day: int
    change_vs_base_percent: Decimal
    updated_at: datetime


class DemandAdaptationLogResponse(BaseModel):
    id: int
    store_id: int
    store_name: str
    product_id: int
    product_name: str
    previous_demand: Decimal
    actual_demand: Decimal
    new_demand: Decimal
    adaptation_factor: Decimal
    period_days: int
    reason: str
    created_at: datetime


class DemandAdaptRequest(BaseModel):
    store_id: int | None = None
    alpha: Decimal | None = Field(default=None, gt=Decimal("0.00"), le=Decimal("1.00"))
    lookback_days: int = Field(default=5, ge=1, le=30)


class DemandAdaptResponse(BaseModel):
    adapted_count: int
    lookback_days: int
    alpha_used: Decimal
    algorithm_note: str
    logs: list[DemandAdaptationLogResponse]


class DemandResetRequest(BaseModel):
    store_id: int | None = None
    product_id: int | None = None


class DemandResetResponse(BaseModel):
    reset_count: int
    message: str


# --- Progression ---
class ProgressionCondition(BaseModel):
    key: str
    label: str
    current_value: str
    target_value: str
    progress_percent: int
    met: bool


class ProgressionStageInfo(BaseModel):
    stage: str
    title: str
    subtitle: str
    unlocked: bool
    is_current: bool
    perks: list[str]
    conditions: list[ProgressionCondition]


class ProgressionStatusResponse(BaseModel):
    current_stage: str
    current_stage_title: str
    current_day: int
    stores_count: int
    can_upgrade: bool
    next_stage: str | None
    next_stage_title: str | None
    can_open_new_store: bool
    max_stores_allowed: int
    stages: list[ProgressionStageInfo]


class StoreNetworkRow(BaseModel):
    store_id: int
    store_name: str
    store_type: str
    level: int
    status: str
    cash_balance: Decimal
    revenue: Decimal
    cogs: Decimal
    operating_expenses: Decimal
    net_profit: Decimal
    inventory_value: Decimal
    owner_withdrawals: Decimal
    units_in_stock: int
    sales_count: int


class NetworkAnalyticsResponse(BaseModel):
    total_stores: int
    total_cash_balance: Decimal
    total_revenue: Decimal
    total_net_profit: Decimal
    total_inventory_value: Decimal
    total_owner_withdrawals: Decimal
    stores: list[StoreNetworkRow]
