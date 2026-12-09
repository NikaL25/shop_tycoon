"""Simulation, Automation, Demand Adaptation, and Business Progression REST endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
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
def run_simulation(
    payload: SimulationRunRequest, db: Session = Depends(get_db)
) -> SimulationRunResponse:
    return SimulationService.run_days(
        db,
        days=payload.days,
        seed=payload.seed,
        run_automation_daily=payload.run_automation_daily,
    )


@router.get("/simulation/days", response_model=list[GameDayResponse])
def list_game_days(
    limit: int = Query(default=30, ge=1, le=200), db: Session = Depends(get_db)
) -> list[GameDayResponse]:
    return SimulationService.list_days(db, limit=limit)


# --- Automation ---
@router.get("/automation/rules", response_model=list[AutomationRuleResponse])
def list_automation_rules(
    store_id: int | None = Query(default=None), db: Session = Depends(get_db)
) -> list[AutomationRuleResponse]:
    return AutomationService.list_rules(db, store_id=store_id)


@router.post(
    "/automation/rules",
    response_model=AutomationRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_automation_rule(
    payload: AutomationRuleCreate, db: Session = Depends(get_db)
) -> AutomationRuleResponse:
    return AutomationService.create_rule(db, payload)


@router.patch("/automation/rules/{rule_id}", response_model=AutomationRuleResponse)
def update_automation_rule(
    rule_id: int, payload: AutomationRuleUpdate, db: Session = Depends(get_db)
) -> AutomationRuleResponse:
    return AutomationService.update_rule(db, rule_id, payload)


@router.delete("/automation/rules/{rule_id}", response_model=MessageResponse)
def delete_automation_rule(
    rule_id: int, db: Session = Depends(get_db)
) -> MessageResponse:
    AutomationService.delete_rule(db, rule_id)
    return MessageResponse(message=f"Automation rule #{rule_id} deleted.")


@router.post("/automation/check", response_model=AutomationCheckResponse)
def run_automation_check(
    store_id: int | None = Query(default=None), db: Session = Depends(get_db)
) -> AutomationCheckResponse:
    return AutomationService.run_check(db, store_id=store_id)


@router.get("/automation/logs", response_model=list[AutomationLogResponse])
def list_automation_logs(
    store_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[AutomationLogResponse]:
    return AutomationService.list_logs(db, store_id=store_id, limit=limit)


# --- Demand Adaptation ---
@router.get("/demand/profiles", response_model=list[DemandProfileResponse])
def list_demand_profiles(
    store_id: int | None = Query(default=None), db: Session = Depends(get_db)
) -> list[DemandProfileResponse]:
    return DemandAdaptationService.list_profiles(db, store_id=store_id)


@router.get("/demand/logs", response_model=list[DemandAdaptationLogResponse])
def list_demand_logs(
    store_id: int | None = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[DemandAdaptationLogResponse]:
    return DemandAdaptationService.list_logs(db, store_id=store_id, limit=limit)


@router.post("/demand/adapt", response_model=DemandAdaptResponse)
def adapt_demand(
    payload: DemandAdaptRequest, db: Session = Depends(get_db)
) -> DemandAdaptResponse:
    return DemandAdaptationService.adapt_demand(
        db,
        store_id=payload.store_id,
        alpha=payload.alpha,
        lookback_days=payload.lookback_days,
    )


@router.post("/demand/reset", response_model=DemandResetResponse)
def reset_demand(
    payload: DemandResetRequest, db: Session = Depends(get_db)
) -> DemandResetResponse:
    return DemandAdaptationService.reset_demand(
        db,
        store_id=payload.store_id,
        product_id=payload.product_id,
    )


# --- Business Progression ---
@router.get("/progression/status", response_model=ProgressionStatusResponse)
def get_progression_status(db: Session = Depends(get_db)) -> ProgressionStatusResponse:
    return ProgressionService.get_status(db)


@router.post("/progression/upgrade", response_model=ProgressionStatusResponse)
def upgrade_business_stage(db: Session = Depends(get_db)) -> ProgressionStatusResponse:
    return ProgressionService.upgrade_stage(db)


@router.get("/progression/network", response_model=NetworkAnalyticsResponse)
def get_network_analytics(db: Session = Depends(get_db)) -> NetworkAnalyticsResponse:
    return ProgressionService.get_network_analytics(db)
