"""Schemas for financial summaries, transactions, charts, and reconciliation."""

from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict


class FinanceSummaryResponse(BaseModel):
    store_id: int | None = None
    store_name: str = "All Stores"
    initial_capital: Decimal
    cash_balance: Decimal
    revenue: Decimal
    cogs: Decimal
    gross_profit: Decimal
    operating_expenses: Decimal
    net_profit: Decimal
    purchases_total: Decimal
    inventory_value: Decimal
    owner_withdrawals: Decimal
    total_sales_count: int
    total_purchases_count: int
    total_customers: int
    gross_margin_percent: Decimal
    accounting_explanation: str


class FinanceTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    store_name: str
    operation_id: int
    transaction_type: str
    amount: Decimal
    description: str
    created_at: datetime


class ReconciliationCheckItem(BaseModel):
    check_name: str
    passed: bool
    expected: str
    actual: str
    difference: str
    note: str


class FinanceReconciliationResponse(BaseModel):
    store_id: int | None = None
    is_balanced: bool
    checked_at: datetime
    checks: list[ReconciliationCheckItem]
    summary_note: str


class DailyFinancePoint(BaseModel):
    day_number: int
    revenue: Decimal
    cogs: Decimal
    gross_profit: Decimal
    operating_expenses: Decimal
    net_profit: Decimal
    customers: int
    successful_sales: int
    missed_sales: int
