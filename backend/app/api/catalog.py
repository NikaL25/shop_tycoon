"""Async Stores, Suppliers, Products, and Inventory REST endpoints (authenticated)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.common import PaginatedResponse
from app.schemas.product import (
    InventoryItemResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)
from app.schemas.store import StoreCreate, StoreResponse, StoreUpdate, SupplierResponse
from app.services.catalog_service import InventoryService, ProductService, StoreService

router = APIRouter(tags=["Catalog & Stores"])


@router.get("/stores", response_model=list[StoreResponse])
async def list_stores(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[StoreResponse]:
    return await StoreService.list_stores(db, owner_id=current_user.id)


@router.post("/stores", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
async def create_store(
    payload: StoreCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoreResponse:
    return await StoreService.create_store(db, owner_id=current_user.id, payload=payload)


@router.get("/stores/{store_id}", response_model=StoreResponse)
async def get_store(
    store_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoreResponse:
    return await StoreService.get_store(db, owner_id=current_user.id, store_id=store_id)


@router.patch("/stores/{store_id}", response_model=StoreResponse)
async def update_store(
    store_id: int,
    payload: StoreUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StoreResponse:
    return await StoreService.update_store(
        db, owner_id=current_user.id, store_id=store_id, payload=payload
    )


@router.get("/suppliers", response_model=list[SupplierResponse])
async def list_suppliers(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SupplierResponse]:
    _ = current_user
    return await ProductService.list_suppliers(db)


@router.get("/products", response_model=PaginatedResponse[ProductResponse])
async def list_products(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    supplier_id: int | None = Query(default=None),
    active_only: bool = Query(default=True),
    sort_by: str = Query(default="name"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ProductResponse]:
    return await ProductService.list_products(
        db,
        owner_id=current_user.id,
        search=search,
        category=category,
        supplier_id=supplier_id,
        active_only=active_only,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED
)
async def create_product(
    payload: ProductCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductResponse:
    return await ProductService.create_product(
        db, owner_id=current_user.id, payload=payload
    )


@router.patch("/products/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProductResponse:
    return await ProductService.update_product(
        db, owner_id=current_user.id, product_id=product_id, payload=payload
    )


@router.get("/inventory", response_model=PaginatedResponse[InventoryItemResponse])
async def list_inventory(
    store_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    stock_status: str | None = Query(default=None, pattern="^(out|low|in_stock)$"),
    sort_by: str = Query(default="product_name"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[InventoryItemResponse]:
    return await InventoryService.list_inventory(
        db,
        owner_id=current_user.id,
        store_id=store_id,
        search=search,
        category=category,
        stock_status=stock_status,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
