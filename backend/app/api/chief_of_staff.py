import logging
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.planning_engine import planning_engine
from app.database import crud
from app.database.db import get_db
from app.evidence.evidence_service import evidence_service
from app.models.planning import AgentRecord, ExecutionPlanRecord
from app.schemas.planning import (
    AgentCreateRequest,
    AgentDefinition,
    AgentUpdateRequest,
    ApprovalDecisionRequest,
    ExecutionPlanOut,
    HealthOut,
    PlanCreateRequest,
    PlanSummaryOut,
    PlanUpdateRequest,
    RejectionDecisionRequest,
)
from app.services.approval_service import approval_service
from app.services.dataset_service import dataset_service
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chief-of-staff", tags=["Chief of Staff"])


def verify_write_access(x_api_key: str | None = Header(default=None)) -> None:
    """Enforce optional API_ACCESS_TOKEN when configured in environment."""
    expected = get_settings().api_access_token.strip()
    if expected and x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)) -> HealthOut:
    crud.seed_default_agents(db)
    agent_count = int(db.scalar(select(func.count(AgentRecord.agent_id))) or 0)
    total_plans = int(db.scalar(select(func.count(ExecutionPlanRecord.plan_id))) or 0)
    pending_approvals = int(
        db.scalar(
            select(func.count(ExecutionPlanRecord.plan_id)).where(
                ExecutionPlanRecord.status.in_(["plan_created", "edited"])
            )
        )
        or 0
    )
    provider_name, _, _ = llm_service.resolve_provider()
    return HealthOut(
        status="ok",
        module="module-1-intelligent-chief-of-staff",
        database="sqlite-connected",
        agent_count=agent_count,
        total_plans=total_plans,
        pending_approvals=pending_approvals,
        llm_provider_configured=provider_name,
        llm_model=llm_service.settings.llm_model,
        llm_available=llm_service.is_llm_configured(),
        taskbench_processed_available=dataset_service.load_processed_summary() is not None,
    )


@router.post("/plan", response_model=ExecutionPlanOut, status_code=201, dependencies=[Depends(verify_write_access)])
def generate_plan(payload: PlanCreateRequest, db: Session = Depends(get_db)) -> ExecutionPlanOut:
    registry = crud.build_registry_from_db(db)
    parsed, plan_out = planning_engine.create_plan(payload, registry=registry)
    logger.info(
        "Generated plan_id=%s tasks=%d dag_valid=%s mode=%s",
        plan_out.plan_id,
        len(plan_out.tasks),
        plan_out.dag_valid,
        plan_out.planner_mode,
    )
    saved = crud.save_execution_plan(db, parsed, plan_out)
    evidence_service.record(
        db,
        module_id="module_1",
        component_id="planning_engine",
        operation_type="plan_generation",
        event_type="plan.created",
        actual_outcome="valid" if saved.dag_valid else "invalid",
        validation_status="passed" if saved.dag_valid else "failed",
        output_reference=saved.plan_id,
        expected_outcome="Persisted plan with validation result",
        metadata={
            "task_count": len(saved.tasks),
            "assigned_task_count": sum(1 for task in saved.tasks if task.assigned_agent),
            "unassigned_task_count": sum(1 for task in saved.tasks if not task.assigned_agent),
            "validation_errors": saved.validation_errors,
            "planner_mode": saved.planner_mode,
            "llm_provider": saved.llm_provider,
            "requirements_count": len(saved.requirements),
        },
        dedupe_key=f"plan-created:{saved.plan_id}",
    )
    db.commit()
    return saved


@router.get("/plans", response_model=list[PlanSummaryOut])
def get_plans(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[PlanSummaryOut]:
    return crud.list_plans(db, limit=limit)


@router.get("/plans/{plan_id}", response_model=ExecutionPlanOut)
def get_plan(plan_id: str, db: Session = Depends(get_db)) -> ExecutionPlanOut:
    plan = crud.get_plan_by_id(db, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail=f"Plan '{plan_id}' not found.")
    return plan


@router.put("/plans/{plan_id}", response_model=ExecutionPlanOut, dependencies=[Depends(verify_write_access)])
def edit_plan(plan_id: str, payload: PlanUpdateRequest, db: Session = Depends(get_db)) -> ExecutionPlanOut:
    updated = approval_service.edit_or_regenerate_plan(db, plan_id, payload)
    evidence_service.record(
        db, "module_1", "planning_approval", "plan_edit", "plan.edited",
        "plan regenerated" if payload.regenerate else "plan edited", "valid" if updated.dag_valid else "invalid",
        output_reference=updated.plan_id, metadata={"task_count": len(updated.tasks), "regenerated": payload.regenerate},
    )
    db.commit()
    return updated


@router.post("/plans/{plan_id}/approve", response_model=ExecutionPlanOut, dependencies=[Depends(verify_write_access)])
def approve_plan(
    plan_id: str,
    payload: ApprovalDecisionRequest | None = None,
    db: Session = Depends(get_db),
) -> ExecutionPlanOut:
    decision = payload or ApprovalDecisionRequest()
    result = approval_service.approve_plan(db, plan_id, decision)
    evidence_service.record(
        db, "module_1", "planning_approval", "human_decision", "plan.approved", "approved",
        output_reference=plan_id, metadata={"reviewer_present": bool(decision.reviewer)}, dedupe_key=f"plan-approved:{plan_id}:{result.updated_at.isoformat() if result.updated_at else ''}",
    )
    db.commit()
    return result


@router.post("/plans/{plan_id}/reject", response_model=ExecutionPlanOut, dependencies=[Depends(verify_write_access)])
def reject_plan(
    plan_id: str,
    payload: RejectionDecisionRequest,
    db: Session = Depends(get_db),
) -> ExecutionPlanOut:
    result = approval_service.reject_plan(db, plan_id, payload)
    evidence_service.record(
        db, "module_1", "planning_approval", "human_decision", "plan.rejected", "rejected",
        output_reference=plan_id, metadata={"reviewer_present": bool(payload.reviewer)},
    )
    db.commit()
    return result


@router.get("/agents", response_model=list[AgentDefinition])
def get_agents(db: Session = Depends(get_db)) -> list[AgentDefinition]:
    return crud.list_agents_from_db(db)


@router.post("/agents", response_model=AgentDefinition, status_code=201, dependencies=[Depends(verify_write_access)])
def register_agent(payload: AgentCreateRequest, db: Session = Depends(get_db)) -> AgentDefinition:
    try:
        return crud.register_agent_in_db(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/agents/{agent_id}", response_model=AgentDefinition, dependencies=[Depends(verify_write_access)])
def update_agent(
    agent_id: str,
    payload: AgentUpdateRequest,
    db: Session = Depends(get_db),
) -> AgentDefinition:
    try:
        return crud.update_agent_in_db(db, agent_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/datasets/summary")
def get_dataset_summary():
    taskbench_summary = dataset_service.load_processed_summary()
    eval_data = dataset_service.load_evaluation_dataset()
    return {
        "taskbench": taskbench_summary,
        "evaluation": {
            "dataset_name": eval_data.get("dataset_name") if eval_data else None,
            "scenario_count": len(eval_data.get("scenarios", [])) if eval_data else 0,
            "source": eval_data.get("source") if eval_data else None,
        },
    }
