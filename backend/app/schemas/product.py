"""Schemas for product catalog and per-store inventory."""

from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    category: str = Field(..., min_length=2, max_length=60)
    icon: str = Field(default="package", max_length=32)
    supplier_id: int | None = None
    base_purchase_price: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("10000.00"))
    base_selling_price: Decimal = Field(..., gt=Decimal("0.00"), le=Decimal("20000.00"))
    base_demand: Decimal = Field(default=Decimal("4.00"), gt=Decimal("0.00"), le=Decimal("40.00"))

    @model_validator(mode="after")
    def validate_margin(self) -> "ProductCreate":
        if self.base_selling_price <= self.base_purchase_price:
            raise ValueError("Selling price must be greater than purchase price.")
        return self


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    category: str | None = Field(default=None, min_length=2, max_length=60)
    base_purchase_price: Decimal | None = Field(default=None, gt=Decimal("0.00"), le=Decimal("10000.00"))
    base_selling_price: Decimal | None = Field(default=None, gt=Decimal("0.00"), le=Decimal("20000.00"))
    is_active: bool | None = None


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    description: str
    category: str
    icon: str
    supplier_id: int | None
    supplier_name: str | None = None
    base_purchase_price: Decimal
    base_selling_price: Decimal
    profit_margin: Decimal = Decimal("0.00")
    is_active: bool
    created_at: datetime


class InventoryItemResponse(BaseModel):
    id: int
    store_id: int
    store_name: str
    product_id: int
    sku: str
    product_name: str
    category: str
    icon: str
    supplier_id: int | None
    supplier_name: str | None
    quantity: int
    avg_unit_cost: Decimal
    base_purchase_price: Decimal
    base_selling_price: Decimal
    stock_value: Decimal
    potential_revenue: Decimal
    is_low_stock: bool
    updated_at: datetime
