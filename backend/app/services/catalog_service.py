"""Async catalog services with strict per-user data isolation: Store, Product, Inventory, Operation."""

from decimal import Decimal
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.decimal_utils import ZERO, to_demand, to_money
from app.core.exceptions import AppError, BusinessRuleError, NotFoundError
from app.models import (
    BusinessState,
    DemandProfile,
    FinanceTransaction,
    Inventory,
    Operation,
    OperationItem,
    Product,
    Store,
    Supplier,
)
from app.schemas.common import PaginatedResponse
from app.schemas.operations import OperationItemResponse, OperationResponse
from app.schemas.product import (
    InventoryItemResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)
from app.schemas.store import StoreCreate, StoreResponse, StoreUpdate, SupplierResponse
from app.services.finance_service import FinanceService


LOW_STOCK_THRESHOLD = 8


class StoreService:
    @staticmethod
    async def list_stores(db: AsyncSession, *, owner_id: int) -> list[StoreResponse]:
        stores = (
            await db.scalars(
                select(Store)
                .where(Store.owner_id == owner_id)
                .order_by(Store.id.asc())
            )
        ).all()
        result: list[StoreResponse] = []
        for store in stores:
            cash = await FinanceService.get_cash_balance(
                db, owner_id=owner_id, store_id=store.id
            )
            inv_val = await FinanceService.get_inventory_value(
                db, owner_id=owner_id, store_id=store.id
            )
            invs = (
                await db.scalars(
                    select(Inventory).where(Inventory.store_id == store.id)
                )
            ).all()
            total_units = sum(i.quantity for i in invs)
            low_stock = sum(1 for i in invs if i.quantity < LOW_STOCK_THRESHOLD)
            result.append(
                StoreResponse(
                    id=store.id,
                    name=store.name,
                    store_type=store.store_type,
                    level=store.level,
                    status=store.status,
                    initial_capital=to_money(store.initial_capital),
                    daily_operating_cost=to_money(store.daily_operating_cost),
                    created_at=store.created_at,
                    cash_balance=cash,
                    inventory_value=inv_val,
                    total_units_in_stock=total_units,
                    low_stock_count=low_stock,
                )
            )
        return result

    @classmethod
    async def get_store(
        cls, db: AsyncSession, *, owner_id: int, store_id: int
    ) -> StoreResponse:
        for s in await cls.list_stores(db, owner_id=owner_id):
            if s.id == store_id:
                return s
        raise NotFoundError(f"Store #{store_id} was not found.")

    @classmethod
    async def create_store(
        cls, db: AsyncSession, *, owner_id: int, payload: StoreCreate
    ) -> StoreResponse:
        state = await db.scalar(
            select(BusinessState).where(BusinessState.owner_id == owner_id)
        )
        if state is None or state.stage != "chain":
            raise BusinessRuleError(
                "You need to reach the Retail Chain stage (Stage 3) before opening additional stores."
            )

        current_count = int(
            await db.scalar(
                select(func.count(Store.id)).where(Store.owner_id == owner_id)
            )
            or 0
        )
        if current_count >= 5:
            raise BusinessRuleError("Maximum of 5 retail chain stores reached.")

        cap = to_money(payload.initial_capital)
        store = Store(
            owner_id=owner_id,
            name=payload.name.strip(),
            store_type="chain_branch",
            level=3,
            status="active",
            initial_capital=cap,
            daily_operating_cost=Decimal("45.00"),
        )
        db.add(store)
        await db.flush()

        cap_op = Operation(
            store_id=store.id,
            operation_type="initial_capital",
            source="system",
            total_amount=cap,
            balance_before=ZERO,
            balance_after=cap,
            description=f"Opening capital investment for new branch '{store.name}'.",
        )
        db.add(cap_op)
        await db.flush()

        db.add(
            FinanceTransaction(
                store_id=store.id,
                operation_id=cap_op.id,
                transaction_type="initial_capital",
                amount=cap,
                description=f"Opening capital for {store.name}",
            )
        )

        # Initialize independent inventory and demand profiles for global + user's own products
        products = (
            await db.scalars(
                select(Product).where(
                    or_(Product.owner_id.is_(None), Product.owner_id == owner_id)
                )
            )
        ).all()
        first_store = await db.scalar(
            select(Store)
            .where(Store.owner_id == owner_id)
            .order_by(Store.id.asc())
            .limit(1)
        )
        base_demands: dict[int, Decimal] = {}
        if first_store:
            dps = (
                await db.scalars(
                    select(DemandProfile).where(DemandProfile.store_id == first_store.id)
                )
            ).all()
            for dp in dps:
                base_demands[dp.product_id] = to_demand(dp.base_demand)

        for prod in products:
            db.add(
                Inventory(
                    store_id=store.id,
                    product_id=prod.id,
                    quantity=0,
                    avg_unit_cost=Decimal("0.0000"),
                )
            )
            bd = base_demands.get(prod.id, Decimal("4.00"))
            db.add(
                DemandProfile(
                    store_id=store.id,
                    product_id=prod.id,
                    base_demand=bd,
                    current_demand=bd,
                    adaptation_factor=Decimal("0.30"),
                    min_demand=Decimal("0.50"),
                    max_demand=Decimal("40.00"),
                    last_adapted_day=0,
                )
            )

        await db.commit()
        return await cls.get_store(db, owner_id=owner_id, store_id=store.id)

    @classmethod
    async def update_store(
        cls, db: AsyncSession, *, owner_id: int, store_id: int, payload: StoreUpdate
    ) -> StoreResponse:
        store = await db.scalar(
            select(Store).where(Store.id == store_id, Store.owner_id == owner_id)
        )
        if store is None:
            raise NotFoundError(f"Store #{store_id} was not found.")
        if payload.name is not None:
            store.name = payload.name.strip()
        if payload.status is not None:
            store.status = payload.status
        await db.commit()
        return await cls.get_store(db, owner_id=owner_id, store_id=store.id)


class ProductService:
    @staticmethod
    async def list_suppliers(db: AsyncSession) -> list[SupplierResponse]:
        rows = (await db.scalars(select(Supplier).order_by(Supplier.name.asc()))).all()
        return [SupplierResponse.model_validate(r) for r in rows]

    @staticmethod
    def _to_response(product: Product) -> ProductResponse:
        buy = to_money(product.base_purchase_price)
        sell = to_money(product.base_selling_price)
        margin = to_money(((sell - buy) / sell) * Decimal("100")) if sell > ZERO else ZERO
        return ProductResponse(
            id=product.id,
            sku=product.sku,
            name=product.name,
            description=product.description,
            category=product.category,
            icon=product.icon,
            supplier_id=product.supplier_id,
            supplier_name=product.supplier.name if product.supplier else None,
            base_purchase_price=buy,
            base_selling_price=sell,
            profit_margin=margin,
            is_active=product.is_active,
            created_at=product.created_at,
        )

    @classmethod
    async def list_products(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        search: str | None = None,
        category: str | None = None,
        supplier_id: int | None = None,
        active_only: bool = True,
        sort_by: str = "name",
        sort_dir: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> PaginatedResponse[ProductResponse]:
        owner_cond = or_(Product.owner_id.is_(None), Product.owner_id == owner_id)
        stmt = select(Product).options(joinedload(Product.supplier)).where(owner_cond)
        count_stmt = select(func.count(Product.id)).where(owner_cond)

        if active_only:
            stmt = stmt.where(Product.is_active.is_(True))
            count_stmt = count_stmt.where(Product.is_active.is_(True))
        if search:
            like = f"%{search.strip()}%"
            cond = or_(
                Product.name.ilike(like),
                Product.sku.ilike(like),
                Product.category.ilike(like),
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        if category:
            stmt = stmt.where(Product.category == category)
            count_stmt = count_stmt.where(Product.category == category)
        if supplier_id is not None:
            stmt = stmt.where(Product.supplier_id == supplier_id)
            count_stmt = count_stmt.where(Product.supplier_id == supplier_id)

        sort_map = {
            "name": Product.name,
            "category": Product.category,
            "purchase_price": Product.base_purchase_price,
            "selling_price": Product.base_selling_price,
            "created_at": Product.created_at,
        }
        sort_col = sort_map.get(sort_by, Product.name)
        order_fn = desc if sort_dir.lower() == "desc" else asc

        total = int(await db.scalar(count_stmt) or 0)
        rows = (
            await db.scalars(
                stmt.order_by(order_fn(sort_col))
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).unique().all()
        total_pages = max(1, (total + page_size - 1) // page_size)
        return PaginatedResponse(
            items=[cls._to_response(p) for p in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    async def create_product(
        cls, db: AsyncSession, *, owner_id: int, payload: ProductCreate
    ) -> ProductResponse:
        if payload.supplier_id is not None and await db.get(Supplier, payload.supplier_id) is None:
            raise NotFoundError(f"Supplier #{payload.supplier_id} was not found.")

        sku_clean = payload.sku.strip().upper()
        name_clean = payload.name.strip()
        dup = await db.scalar(
            select(Product).where(
                or_(Product.owner_id.is_(None), Product.owner_id == owner_id),
                or_(Product.sku == sku_clean, Product.name == name_clean),
            )
        )
        if dup is not None:
            raise BusinessRuleError("A product with this SKU or name already exists.")

        product = Product(
            owner_id=owner_id,
            sku=sku_clean,
            name=name_clean,
            description=payload.description.strip(),
            category=payload.category.strip(),
            icon=payload.icon.strip() or "package",
            supplier_id=payload.supplier_id,
            base_purchase_price=to_money(payload.base_purchase_price),
            base_selling_price=to_money(payload.base_selling_price),
            is_active=True,
        )
        db.add(product)
        await db.flush()

        # Initialize inventory (0) and demand profile ONLY for this user's stores
        stores = (
            await db.scalars(select(Store).where(Store.owner_id == owner_id))
        ).all()
        bd = to_demand(payload.base_demand)
        for store in stores:
            db.add(
                Inventory(
                    store_id=store.id,
                    product_id=product.id,
                    quantity=0,
                    avg_unit_cost=Decimal("0.0000"),
                )
            )
            db.add(
                DemandProfile(
                    store_id=store.id,
                    product_id=product.id,
                    base_demand=bd,
                    current_demand=bd,
                    adaptation_factor=Decimal("0.30"),
                    min_demand=Decimal("0.50"),
                    max_demand=Decimal("40.00"),
                    last_adapted_day=0,
                )
            )

        await db.commit()
        product = await db.scalar(
            select(Product)
            .options(joinedload(Product.supplier))
            .where(Product.id == product.id)
        )
        return cls._to_response(product)

    @classmethod
    async def update_product(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        product_id: int,
        payload: ProductUpdate,
    ) -> ProductResponse:
        # Users can only edit their own custom products (never mutate another user's or shared global products)
        product = await db.scalar(
            select(Product)
            .options(joinedload(Product.supplier))
            .where(Product.id == product_id, Product.owner_id == owner_id)
        )
        if product is None:
            raise NotFoundError(f"Product #{product_id} was not found or cannot be edited.")

        new_buy = (
            to_money(payload.base_purchase_price)
            if payload.base_purchase_price is not None
            else to_money(product.base_purchase_price)
        )
        new_sell = (
            to_money(payload.base_selling_price)
            if payload.base_selling_price is not None
            else to_money(product.base_selling_price)
        )
        if new_sell <= new_buy:
            raise AppError("Selling price must be greater than purchase price.")

        if payload.name is not None:
            product.name = payload.name.strip()
        if payload.description is not None:
            product.description = payload.description.strip()
        if payload.category is not None:
            product.category = payload.category.strip()
        if payload.base_purchase_price is not None:
            product.base_purchase_price = new_buy
        if payload.base_selling_price is not None:
            product.base_selling_price = new_sell
        if payload.is_active is not None:
            product.is_active = payload.is_active

        await db.commit()
        await db.refresh(product)
        return cls._to_response(product)


class InventoryService:
    @staticmethod
    async def list_inventory(
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int | None = None,
        search: str | None = None,
        category: str | None = None,
        stock_status: str | None = None,
        sort_by: str = "product_name",
        sort_dir: str = "asc",
        page: int = 1,
        page_size: int = 50,
    ) -> PaginatedResponse[InventoryItemResponse]:
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(Inventory)
            .join(Product, Inventory.product_id == Product.id)
            .join(Store, Inventory.store_id == Store.id)
            .options(
                joinedload(Inventory.store),
                joinedload(Inventory.product).joinedload(Product.supplier),
            )
            .where(Store.owner_id == owner_id, Product.is_active.is_(True))
        )
        count_stmt = (
            select(func.count(Inventory.id))
            .join(Product, Inventory.product_id == Product.id)
            .join(Store, Inventory.store_id == Store.id)
            .where(Store.owner_id == owner_id, Product.is_active.is_(True))
        )

        if store_id is not None:
            stmt = stmt.where(Inventory.store_id == store_id)
            count_stmt = count_stmt.where(Inventory.store_id == store_id)
        if search:
            like = f"%{search.strip()}%"
            cond = or_(
                Product.name.ilike(like),
                Product.sku.ilike(like),
                Product.category.ilike(like),
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        if category:
            stmt = stmt.where(Product.category == category)
            count_stmt = count_stmt.where(Product.category == category)

        if stock_status == "out":
            stmt = stmt.where(Inventory.quantity == 0)
            count_stmt = count_stmt.where(Inventory.quantity == 0)
        elif stock_status == "low":
            stmt = stmt.where(
                Inventory.quantity > 0, Inventory.quantity < LOW_STOCK_THRESHOLD
            )
            count_stmt = count_stmt.where(
                Inventory.quantity > 0, Inventory.quantity < LOW_STOCK_THRESHOLD
            )
        elif stock_status == "in_stock":
            stmt = stmt.where(Inventory.quantity > 0)
            count_stmt = count_stmt.where(Inventory.quantity > 0)

        sort_map = {
            "product_name": Product.name,
            "category": Product.category,
            "quantity": Inventory.quantity,
            "selling_price": Product.base_selling_price,
            "purchase_price": Product.base_purchase_price,
            "updated_at": Inventory.updated_at,
        }
        sort_col = sort_map.get(sort_by, Product.name)
        order_fn = desc if sort_dir.lower() == "desc" else asc

        total = int(await db.scalar(count_stmt) or 0)
        rows = (
            await db.scalars(
                stmt.order_by(order_fn(sort_col), Inventory.id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).unique().all()

        items: list[InventoryItemResponse] = []
        for inv in rows:
            prod = inv.product
            buy = to_money(prod.base_purchase_price)
            sell = to_money(prod.base_selling_price)
            avg_cost = to_money(inv.avg_unit_cost)
            stock_val = to_money(Decimal(inv.quantity) * Decimal(inv.avg_unit_cost))
            pot_rev = to_money(Decimal(inv.quantity) * sell)
            items.append(
                InventoryItemResponse(
                    id=inv.id,
                    store_id=inv.store_id,
                    store_name=inv.store.name,
                    product_id=inv.product_id,
                    sku=prod.sku,
                    product_name=prod.name,
                    category=prod.category,
                    icon=prod.icon,
                    supplier_id=prod.supplier_id,
                    supplier_name=prod.supplier.name if prod.supplier else None,
                    quantity=inv.quantity,
                    avg_unit_cost=avg_cost,
                    base_purchase_price=buy,
                    base_selling_price=sell,
                    stock_value=stock_val,
                    potential_revenue=pot_rev,
                    is_low_stock=inv.quantity < LOW_STOCK_THRESHOLD,
                    updated_at=inv.updated_at,
                )
            )

        total_pages = max(1, (total + page_size - 1) // page_size)
        return PaginatedResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )


class OperationService:
    @staticmethod
    def to_response(op: Operation) -> OperationResponse:
        delta = to_money(Decimal(op.balance_after) - Decimal(op.balance_before))
        item_responses = [
            OperationItemResponse(
                id=it.id,
                product_id=it.product_id,
                product_name=it.product.name if it.product else f"Product #{it.product_id}",
                product_sku=it.product.sku if it.product else "",
                quantity=it.quantity,
                unit_price=to_money(it.unit_price),
                unit_cost_snapshot=to_money(it.unit_cost_snapshot),
                total_amount=to_money(it.total_amount),
                stock_before=it.stock_before,
                stock_after=it.stock_after,
            )
            for it in op.items
        ]
        return OperationResponse(
            id=op.id,
            store_id=op.store_id,
            store_name=op.store.name if op.store else f"Store #{op.store_id}",
            game_day_id=op.game_day_id,
            game_day_number=op.game_day.day_number if op.game_day else None,
            supplier_id=op.supplier_id,
            supplier_name=op.supplier.name if op.supplier else None,
            operation_type=op.operation_type,
            source=op.source,
            total_amount=to_money(op.total_amount),
            balance_before=to_money(op.balance_before),
            balance_after=to_money(op.balance_after),
            balance_delta=delta,
            description=op.description,
            created_at=op.created_at,
            items=item_responses,
        )

    @classmethod
    async def list_operations(
        cls,
        db: AsyncSession,
        *,
        owner_id: int,
        store_id: int | None = None,
        operation_type: str | None = None,
        source: str | None = None,
        search: str | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[OperationResponse]:
        if store_id is not None:
            await FinanceService._assert_user_store(db, owner_id=owner_id, store_id=store_id)

        stmt = (
            select(Operation)
            .join(Store, Operation.store_id == Store.id)
            .options(
                joinedload(Operation.store),
                joinedload(Operation.supplier),
                joinedload(Operation.game_day),
                joinedload(Operation.items).joinedload(OperationItem.product),
            )
            .where(Store.owner_id == owner_id)
        )
        count_stmt = (
            select(func.count(Operation.id))
            .join(Store, Operation.store_id == Store.id)
            .where(Store.owner_id == owner_id)
        )

        if store_id is not None:
            stmt = stmt.where(Operation.store_id == store_id)
            count_stmt = count_stmt.where(Operation.store_id == store_id)
        if operation_type:
            stmt = stmt.where(Operation.operation_type == operation_type)
            count_stmt = count_stmt.where(Operation.operation_type == operation_type)
        if source:
            stmt = stmt.where(Operation.source == source)
            count_stmt = count_stmt.where(Operation.source == source)
        if search:
            like = f"%{search.strip()}%"
            cond = Operation.description.ilike(like)
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        sort_map = {
            "created_at": Operation.created_at,
            "total_amount": Operation.total_amount,
            "operation_type": Operation.operation_type,
            "id": Operation.id,
        }
        sort_col = sort_map.get(sort_by, Operation.created_at)
        order_fn = desc if sort_dir.lower() == "desc" else asc

        total = int(await db.scalar(count_stmt) or 0)
        rows = (
            await db.scalars(
                stmt.order_by(order_fn(sort_col), Operation.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).unique().all()
        total_pages = max(1, (total + page_size - 1) // page_size)
        return PaginatedResponse(
            items=[cls.to_response(op) for op in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    async def get_operation(
        cls, db: AsyncSession, *, owner_id: int, operation_id: int
    ) -> OperationResponse:
        result = await db.execute(
            select(Operation)
            .join(Store, Operation.store_id == Store.id)
            .options(
                joinedload(Operation.store),
                joinedload(Operation.supplier),
                joinedload(Operation.game_day),
                joinedload(Operation.items).joinedload(OperationItem.product),
            )
            .where(Operation.id == operation_id, Store.owner_id == owner_id)
        )
        op = result.unique().scalar_one_or_none()
        if op is None:
            raise NotFoundError(f"Operation #{operation_id} was not found.")
        return cls.to_response(op)
