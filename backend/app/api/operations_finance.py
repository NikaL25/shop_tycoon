"""Purchases, Sales, Operations, and Finance REST endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.finance import (
    DailyFinancePoint,
    FinanceReconciliationResponse,
    FinanceSummaryResponse,
    FinanceTransactionResponse,
)
from app.schemas.operations import (
    OperatingExpenseCreate,
    OperationResponse,
    OwnerWithdrawalCreate,
    PurchaseCreate,
    SaleCreate,
)
from app.services.catalog_service import OperationService
from app.services.finance_service import FinanceService
from app.services.purchase_service import PurchaseService
from app.services.sales_service import SalesService

router = APIRouter(tags=["Operations & Finance"])


@router.post(
    "/purchases", response_model=OperationResponse, status_code=status.HTTP_201_CREATED
)
def create_purchase(
    payload: PurchaseCreate, db: Session = Depends(get_db)
) -> OperationResponse:
    op = PurchaseService.execute_purchase(
        db,
        store_id=payload.store_id,
        supplier_id=payload.supplier_id,
        items=payload.items,
        description=payload.description,
        source="manual",
    )
    return OperationService.to_response(op)


@router.post(
    "/sales", response_model=OperationResponse, status_code=status.HTTP_201_CREATED
)
def create_sale(
    payload: SaleCreate, db: Session = Depends(get_db)
) -> OperationResponse:
    op = SalesService.execute_sale(
        db,
        store_id=payload.store_id,
        items=payload.items,
        description=payload.description,
        source="manual",
    )
    return OperationService.to_response(op)


@router.get("/operations", response_model=PaginatedResponse[OperationResponse])
def list_operations(
    store_id: int | None = Query(default=None),
    operation_type: str | None = Query(default=None),
    source: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OperationResponse]:
    return OperationService.list_operations(
        db,
        store_id=store_id,
        operation_type=operation_type,
        source=source,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/operations/{operation_id}", response_model=OperationResponse)
def get_operation(
    operation_id: int, db: Session = Depends(get_db)
) -> OperationResponse:
    return OperationService.get_operation(db, operation_id)


@router.get("/finance/summary", response_model=FinanceSummaryResponse)
def get_finance_summary(
    store_id: int | None = Query(default=None), db: Session = Depends(get_db)
) -> FinanceSummaryResponse:
    return FinanceService.get_summary(db, store_id=store_id)


@router.get(
    "/finance/transactions",
    response_model=PaginatedResponse[FinanceTransactionResponse],
)
def list_finance_transactions(
    store_id: int | None = Query(default=None),
    transaction_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FinanceTransactionResponse]:
    return FinanceService.list_transactions(
        db,
        store_id=store_id,
        transaction_type=transaction_type,
        page=page,
        page_size=page_size,
    )


@router.get("/finance/daily", response_model=list[DailyFinancePoint])
def get_daily_finance(
    store_id: int | None = Query(default=None), db: Session = Depends(get_db)
) -> list[DailyFinancePoint]:
    return FinanceService.get_daily_series(db, store_id=store_id)


@router.get("/finance/reconcile", response_model=FinanceReconciliationResponse)
def reconcile_finances(
    store_id: int | None = Query(default=None), db: Session = Depends(get_db)
) -> FinanceReconciliationResponse:
    return FinanceService.reconcile(db, store_id=store_id)


@router.post(
    "/finance/expenses",
    response_model=OperationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_operating_expense(
    payload: OperatingExpenseCreate, db: Session = Depends(get_db)
) -> OperationResponse:
    op = FinanceService.record_operating_expense(
        db,
        store_id=payload.store_id,
        amount=payload.amount,
        description=payload.description,
        source="manual",
    )
    return OperationService.get_operation(db, op.id)


@router.post(
    "/finance/withdrawals",
    response_model=OperationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_owner_withdrawal(
    payload: OwnerWithdrawalCreate, db: Session = Depends(get_db)
) -> OperationResponse:
    op = FinanceService.record_owner_withdrawal(
        db,
        store_id=payload.store_id,
        amount=payload.amount,
        description=payload.description,
    )
    return OperationService.get_operation(db, op.id)
