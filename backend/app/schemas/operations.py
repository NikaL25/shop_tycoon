"""Schemas for purchases, sales, expenses, withdrawals, and operation history."""

from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class LineItemInput(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0, le=10000)
    unit_price: Decimal | None = Field(default=None, gt=Decimal("0.00"), le=Decimal("20000.00"))


class PurchaseCreate(BaseModel):
    store_id: int = Field(..., gt=0)
    supplier_id: int | None = None
    items: list[LineItemInput] = Field(..., min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=500)


class SaleCreate(BaseModel):
    store_id: int = Field(..., gt=0)
    items: list[LineItemInput] = Field(..., min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=500)


class OperatingExpenseCreate(BaseModel):
    store_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("100000.00"))
    description: str = Field(..., min_length=2, max_length=500)


class OwnerWithdrawalCreate(BaseModel):
    store_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("1000000.00"))
    description: str = Field(default="Owner profit withdrawal", min_length=2, max_length=500)


class OperationItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    product_sku: str
    quantity: int
    unit_price: Decimal
    unit_cost_snapshot: Decimal
    total_amount: Decimal
    stock_before: int
    stock_after: int


class OperationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    store_name: str
    game_day_id: int | None
    game_day_number: int | None = None
    supplier_id: int | None
    supplier_name: str | None = None
    operation_type: str
    source: str
    total_amount: Decimal
    balance_before: Decimal
    balance_after: Decimal
    balance_delta: Decimal
    description: str
    created_at: datetime
    items: list[OperationItemResponse] = []
