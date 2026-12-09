"""Schemas for stores and suppliers."""

from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class StoreCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    initial_capital: Decimal = Field(default=Decimal("1000.00"), ge=Decimal("100.00"), le=Decimal("50000.00"))


class StoreUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    status: str | None = Field(default=None, pattern="^(active|inactive)$")


class StoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    store_type: str
    level: int
    status: str
    initial_capital: Decimal
    daily_operating_cost: Decimal
    created_at: datetime
    cash_balance: Decimal = Decimal("0.00")
    inventory_value: Decimal = Decimal("0.00")
    total_units_in_stock: int = 0
    low_stock_count: int = 0


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category_focus: str
    reliability_note: str
    created_at: datetime
