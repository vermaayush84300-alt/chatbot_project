from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.planning_engine import planning_engine
from app.database import crud
from app.schemas.planning import (
    ApprovalDecisionRequest,
    ExecutionPlanOut,
    PlanCreateRequest,
    PlanUpdateRequest,
    RejectionDecisionRequest,
    TaskNode,
)


class ApprovalService:
    """Manages human review, plan editing, regeneration, approval, and rejection."""

    def edit_or_regenerate_plan(
        self,
        db: Session,
        plan_id: str,
        payload: PlanUpdateRequest,
    ) -> ExecutionPlanOut:
        record = crud.get_plan_record(db, plan_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Plan '{plan_id}' not found.")
        if record.status == "approved":
            raise HTTPException(status_code=409, detail="Approved plans cannot be edited without regenerating a new plan.")

        current = crud._plan_record_to_schema(record)
        reg = crud.build_registry_from_db(db)

        if payload.regenerate:
            regen_request = PlanCreateRequest(
                instruction=current.original_instruction,
                constraints=payload.constraints if payload.constraints is not None else current.constraints,
                priority=payload.priority if payload.priority is not None else current.priority,
                deadline=payload.deadline if payload.deadline is not None else current.deadline,
                use_llm=True,
            )
            _, fresh = planning_engine.create_plan(regen_request, registry=reg)
            fresh = fresh.model_copy(
                update={
                    "plan_id": current.plan_id,
                    "request_id": current.request_id,
                    "created_at": current.created_at,
                    "status": "plan_created" if fresh.dag_valid else "invalid",
                    "approval_records": current.approval_records,
                }
            )
            return crud.update_plan_in_db(db, record, fresh)

        if payload.tasks is not None:
            new_tasks = [
                TaskNode(
                    task_id=t.task_id,
                    description=t.description,
                    objective=t.objective or t.description,
                    task_type=t.task_type,
                    assigned_agent=t.assigned_agent,
                    required_capabilities=t.required_capabilities,
                    required_inputs=t.required_inputs,
                    expected_output=t.expected_output,
                    depends_on=t.depends_on,
                    priority=t.priority,
                    complexity=t.complexity,
                    validation_criteria=t.validation_criteria,
                )
                for t in payload.tasks
            ]
        else:
            new_tasks = current.tasks

        re_evaluated = planning_engine.re_evaluate_plan(
            existing=current,
            updated_tasks=new_tasks,
            goal=payload.goal,
            summary=payload.summary,
            constraints=payload.constraints,
            priority=payload.priority,
            deadline=payload.deadline,
            registry=reg,
        )
        return crud.update_plan_in_db(db, record, re_evaluated)

    def approve_plan(
        self,
        db: Session,
        plan_id: str,
        payload: ApprovalDecisionRequest,
    ) -> ExecutionPlanOut:
        record = crud.get_plan_record(db, plan_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Plan '{plan_id}' not found.")
        if record.status == "rejected":
            raise HTTPException(status_code=409, detail="Rejected plan cannot be approved.")

        current = crud._plan_record_to_schema(record)
        reg = crud.build_registry_from_db(db)
        revalidated = planning_engine.re_evaluate_plan(existing=current, updated_tasks=current.tasks, registry=reg)
        if not revalidated.dag_valid or revalidated.validation_errors:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Plan failed validation and cannot be approved.",
                    "validation_errors": revalidated.validation_errors,
                },
            )
        return crud.add_approval_decision(
            db=db,
            record=record,
            decision="approved",
            reviewer=payload.reviewer,
            comment=payload.comment or "Approved for downstream Module 2+ handoff (no tasks executed in Module 1).",
        )

    def reject_plan(
        self,
        db: Session,
        plan_id: str,
        payload: RejectionDecisionRequest,
    ) -> ExecutionPlanOut:
        record = crud.get_plan_record(db, plan_id)
        if not record:
            raise HTTPException(status_code=404, detail=f"Plan '{plan_id}' not found.")
        if record.status == "approved":
            raise HTTPException(status_code=409, detail="Approved plan cannot be rejected.")
        return crud.add_approval_decision(
            db=db,
            record=record,
            decision="rejected",
            reviewer=payload.reviewer,
            comment=payload.reason,
        )


approval_service = ApprovalService()
