"""Async Simulation, Automation, Demand Adaptation, and Business Progression REST endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.common import MessageResponse
from app.schemas.gameplay import (
    AutomationCheckResponse,
    AutomationLogResponse,
    AutomationRuleCreate,
    AutomationRuleResponse,
    AutomationRuleUpdate,
    DemandAdaptRequest,
    DemandAdaptResponse,
    DemandAdaptationLogResponse,
    DemandProfileResponse,
    DemandResetRequest,
    DemandResetResponse,
    GameDayResponse,
    NetworkAnalyticsResponse,
    ProgressionStatusResponse,
    SimulationRunRequest,
    SimulationRunResponse,
)
from app.services.automation_service import AutomationService
from app.services.demand_service import DemandAdaptationService
from app.services.progression_service import ProgressionService
from app.services.simulation_service import SimulationService

router = APIRouter(tags=["Gameplay Systems"])


# --- Simulation ---
@router.post("/simulation/run", response_model=SimulationRunResponse)
async def run_simulation(
    payload: SimulationRunRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SimulationRunResponse:
    return await SimulationService.run_days(
        db,
        owner_id=current_user.id,
        days=payload.days,
        seed=payload.seed,
        run_automation_daily=payload.run_automation_daily,
    )


@router.get("/simulation/days", response_model=list[GameDayResponse])
async def list_game_days(
    limit: int = Query(default=30, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[GameDayResponse]:
    return await SimulationService.list_days(
        db, owner_id=current_user.id, limit=limit
    )


# --- Automation ---
@router.get("/automation/rules", response_model=list[AutomationRuleResponse])
async def list_automation_rules(
    store_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[AutomationRuleResponse]:
    return await AutomationService.list_rules(
        db, owner_id=current_user.id, store_id=store_id
    )


@router.post(
    "/automation/rules",
    response_model=AutomationRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_automation_rule(
    payload: AutomationRuleCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AutomationRuleResponse:
    return await AutomationService.create_rule(
        db, owner_id=current_user.id, payload=payload
    )


@router.patch("/automation/rules/{rule_id}", response_model=AutomationRuleResponse)
async def update_automation_rule(
    rule_id: int,
    payload: AutomationRuleUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AutomationRuleResponse:
    return await AutomationService.update_rule(
        db, owner_id=current_user.id, rule_id=rule_id, payload=payload
    )


@router.delete("/automation/rules/{rule_id}", response_model=MessageResponse)
async def delete_automation_rule(
    rule_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await AutomationService.delete_rule(
        db, owner_id=current_user.id, rule_id=rule_id
    )
    return MessageResponse(message=f"Automation rule #{rule_id} deleted.")


@router.post("/automation/check", response_model=AutomationCheckResponse)
async def run_automation_check(
    store_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AutomationCheckResponse:
    return await AutomationService.run_check(
        db, owner_id=current_user.id, store_id=store_id
    )


@router.get("/automation/logs", response_model=list[AutomationLogResponse])
async def list_automation_logs(
    store_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[AutomationLogResponse]:
    return await AutomationService.list_logs(
        db, owner_id=current_user.id, store_id=store_id, limit=limit
    )


# --- Demand Adaptation ---
@router.get("/demand/profiles", response_model=list[DemandProfileResponse])
async def list_demand_profiles(
    store_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DemandProfileResponse]:
    return await DemandAdaptationService.list_profiles(
        db, owner_id=current_user.id, store_id=store_id
    )


@router.get("/demand/logs", response_model=list[DemandAdaptationLogResponse])
async def list_demand_logs(
    store_id: int | None = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DemandAdaptationLogResponse]:
    return await DemandAdaptationService.list_logs(
        db, owner_id=current_user.id, store_id=store_id, limit=limit
    )


@router.post("/demand/adapt", response_model=DemandAdaptResponse)
async def adapt_demand(
    payload: DemandAdaptRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DemandAdaptResponse:
    return await DemandAdaptationService.adapt_demand(
        db,
        owner_id=current_user.id,
        store_id=payload.store_id,
        alpha=payload.alpha,
        lookback_days=payload.lookback_days,
    )


@router.post("/demand/reset", response_model=DemandResetResponse)
async def reset_demand(
    payload: DemandResetRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DemandResetResponse:
    return await DemandAdaptationService.reset_demand(
        db,
        owner_id=current_user.id,
        store_id=payload.store_id,
        product_id=payload.product_id,
    )


# --- Business Progression ---
@router.get("/progression/status", response_model=ProgressionStatusResponse)
async def get_progression_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProgressionStatusResponse:
    return await ProgressionService.get_status(db, owner_id=current_user.id)


@router.post("/progression/upgrade", response_model=ProgressionStatusResponse)
async def upgrade_business_stage(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProgressionStatusResponse:
    return await ProgressionService.upgrade_stage(db, owner_id=current_user.id)


@router.get("/progression/network", response_model=NetworkAnalyticsResponse)
async def get_network_analytics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NetworkAnalyticsResponse:
    return await ProgressionService.get_network_analytics(db, owner_id=current_user.id)
