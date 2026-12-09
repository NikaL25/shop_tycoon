"""Stores, Suppliers, Products, and Inventory REST endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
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
def list_stores(db: Session = Depends(get_db)) -> list[StoreResponse]:
    return StoreService.list_stores(db)


@router.post("/stores", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
def create_store(payload: StoreCreate, db: Session = Depends(get_db)) -> StoreResponse:
    return StoreService.create_store(db, payload)


@router.get("/stores/{store_id}", response_model=StoreResponse)
def get_store(store_id: int, db: Session = Depends(get_db)) -> StoreResponse:
    return StoreService.get_store(db, store_id)


@router.patch("/stores/{store_id}", response_model=StoreResponse)
def update_store(
    store_id: int, payload: StoreUpdate, db: Session = Depends(get_db)
) -> StoreResponse:
    return StoreService.update_store(db, store_id, payload)


@router.get("/suppliers", response_model=list[SupplierResponse])
def list_suppliers(db: Session = Depends(get_db)) -> list[SupplierResponse]:
    return ProductService.list_suppliers(db)


@router.get("/products", response_model=PaginatedResponse[ProductResponse])
def list_products(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    supplier_id: int | None = Query(default=None),
    active_only: bool = Query(default=True),
    sort_by: str = Query(default="name"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductResponse]:
    return ProductService.list_products(
        db,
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
def create_product(
    payload: ProductCreate, db: Session = Depends(get_db)
) -> ProductResponse:
    return ProductService.create_product(db, payload)


@router.patch("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)
) -> ProductResponse:
    return ProductService.update_product(db, product_id, payload)


@router.get("/inventory", response_model=PaginatedResponse[InventoryItemResponse])
def list_inventory(
    store_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    stock_status: str | None = Query(default=None, pattern="^(out|low|in_stock)$"),
    sort_by: str = Query(default="product_name"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[InventoryItemResponse]:
    return InventoryService.list_inventory(
        db,
        store_id=store_id,
        search=search,
        category=category,
        stock_status=stock_status,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
