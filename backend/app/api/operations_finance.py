"""Async Purchases, Sales, Operations, and Finance REST endpoints (authenticated)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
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
async def create_purchase(
    payload: PurchaseCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OperationResponse:
    op = await PurchaseService.execute_purchase(
        db,
        owner_id=current_user.id,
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
async def create_sale(
    payload: SaleCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OperationResponse:
    op = await SalesService.execute_sale(
        db,
        owner_id=current_user.id,
        store_id=payload.store_id,
        items=payload.items,
        description=payload.description,
        source="manual",
    )
    return OperationService.to_response(op)


@router.get("/operations", response_model=PaginatedResponse[OperationResponse])
async def list_operations(
    store_id: int | None = Query(default=None),
    operation_type: str | None = Query(default=None),
    source: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[OperationResponse]:
    return await OperationService.list_operations(
        db,
        owner_id=current_user.id,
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
async def get_operation(
    operation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OperationResponse:
    return await OperationService.get_operation(
        db, owner_id=current_user.id, operation_id=operation_id
    )


@router.get("/finance/summary", response_model=FinanceSummaryResponse)
async def get_finance_summary(
    store_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FinanceSummaryResponse:
    return await FinanceService.get_summary(
        db, owner_id=current_user.id, store_id=store_id
    )


@router.get(
    "/finance/transactions",
    response_model=PaginatedResponse[FinanceTransactionResponse],
)
async def list_finance_transactions(
    store_id: int | None = Query(default=None),
    transaction_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[FinanceTransactionResponse]:
    return await FinanceService.list_transactions(
        db,
        owner_id=current_user.id,
        store_id=store_id,
        transaction_type=transaction_type,
        page=page,
        page_size=page_size,
    )


@router.get("/finance/daily", response_model=list[DailyFinancePoint])
async def get_daily_finance(
    store_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DailyFinancePoint]:
    return await FinanceService.get_daily_series(
        db, owner_id=current_user.id, store_id=store_id
    )


@router.get("/finance/reconcile", response_model=FinanceReconciliationResponse)
async def reconcile_finances(
    store_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FinanceReconciliationResponse:
    return await FinanceService.reconcile(
        db, owner_id=current_user.id, store_id=store_id
    )


@router.post(
    "/finance/expenses",
    response_model=OperationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_operating_expense(
    payload: OperatingExpenseCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OperationResponse:
    op = await FinanceService.record_operating_expense(
        db,
        owner_id=current_user.id,
        store_id=payload.store_id,
        amount=payload.amount,
        description=payload.description,
        source="manual",
    )
    return await OperationService.get_operation(
        db, owner_id=current_user.id, operation_id=op.id
    )


@router.post(
    "/finance/withdrawals",
    response_model=OperationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_owner_withdrawal(
    payload: OwnerWithdrawalCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OperationResponse:
    op = await FinanceService.record_owner_withdrawal(
        db,
        owner_id=current_user.id,
        store_id=payload.store_id,
        amount=payload.amount,
        description=payload.description,
    )
    return await OperationService.get_operation(
        db, owner_id=current_user.id, operation_id=op.id
    )
