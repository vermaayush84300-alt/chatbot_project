import hashlib
import json
import uuid
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependency_manager import dependency_manager
from app.database import crud
from app.execution.agents.agent_registry_adapter import agent_registry_adapter
from app.execution.engine.state_machine import transition_execution_status
from app.execution.models.execution_models import ExecutionEvent, ExecutionSession, ExecutionTask
from app.execution.schemas.execution import ExecutionConfig, ExecutionStatus, TaskExecutionState


ACTIVE_EXECUTION_STATUSES = {
    ExecutionStatus.CREATED.value,
    ExecutionStatus.INITIALIZING.value,
    ExecutionStatus.READY.value,
    ExecutionStatus.RUNNING.value,
    ExecutionStatus.PAUSED.value,
    ExecutionStatus.WAITING_FOR_APPROVAL.value,
}


def compute_plan_version(plan_id: str, goal: str, tasks: list[dict]) -> str:
    payload = json.dumps({"plan_id": plan_id, "goal": goal, "tasks": tasks}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class PlanIntegrationAdapter:
    """Converts a validated, human-approved Module 1 plan into a Module 2 ExecutionSession."""

    def initialize_from_plan(
        self,
        db: Session,
        plan_id: str,
        config: ExecutionConfig | None = None,
    ) -> ExecutionSession:
        cfg = config or ExecutionConfig()
        plan_record = crud.get_plan_record(db, plan_id)
        if not plan_record:
            raise HTTPException(status_code=404, detail=f"Module 1 plan '{plan_id}' not found.")

        if plan_record.status != "approved":
            raise HTTPException(
                status_code=409,
                detail=f"Plan '{plan_id}' has status '{plan_record.status}'. Only approved plans can be executed.",
            )

        if not plan_record.dag_valid:
            raise HTTPException(
                status_code=422,
                detail=f"Plan '{plan_id}' has an invalid DAG and cannot be executed.",
            )

        plan_schema = crud._plan_record_to_schema(plan_record)
        if not plan_schema.approval_records:
            raise HTTPException(
                status_code=409,
                detail=f"Plan '{plan_id}' has no approval audit record.",
            )

        latest_approval = plan_schema.approval_records[0]
        if latest_approval.decision != "approved":
            raise HTTPException(
                status_code=409,
                detail=f"Latest approval decision for '{plan_id}' is '{latest_approval.decision}'.",
            )

        # Check for duplicate active execution
        existing_active = db.scalar(
            select(ExecutionSession).where(
                ExecutionSession.source_plan_id == plan_id,
                ExecutionSession.status.in_(ACTIVE_EXECUTION_STATUSES),
            )
        )
        if existing_active:
            raise HTTPException(
                status_code=409,
                detail=f"An active execution '{existing_active.execution_id}' already exists for plan '{plan_id}'.",
            )

        task_dicts = [t.model_dump() for t in plan_schema.tasks]
        dag = dependency_manager.analyze(task_dicts)
        if not dag.valid:
            raise HTTPException(
                status_code=422,
                detail=f"Plan '{plan_id}' failed DAG verification: {'; '.join(dag.errors)}",
            )

        plan_version = compute_plan_version(plan_id, plan_schema.goal, task_dicts)
        execution_id = f"exec_{uuid.uuid4().hex[:10]}"

        session = ExecutionSession(
            execution_id=execution_id,
            source_plan_id=plan_id,
            plan_version=plan_version,
            original_objective=plan_schema.original_instruction,
            status=ExecutionStatus.CREATED.value,
            current_stage="initializing",
            total_tasks=len(plan_schema.tasks),
            pending_tasks=len(plan_schema.tasks),
            config_json=cfg.model_dump_json(),
        )
        db.add(session)

        # Transition CREATED -> INITIALIZING
        session.status = transition_execution_status(
            ExecutionStatus.CREATED, ExecutionStatus.INITIALIZING
        ).value

        for idx, task in enumerate(plan_schema.tasks):
            resolved_agent = agent_registry_adapter.resolve_agent(db, task.assigned_agent)
            initial_state = (
                TaskExecutionState.WAITING_FOR_APPROVAL.value
                if not resolved_agent
                else TaskExecutionState.PENDING.value
            )
            db.add(
                ExecutionTask(
                    task_execution_id=f"{execution_id}_{task.task_id}",
                    execution_id=execution_id,
                    plan_task_id=task.task_id,
                    position=idx,
                    description=task.description,
                    objective=task.objective,
                    task_type=task.task_type,
                    agent_id=resolved_agent.agent_id if resolved_agent else None,
                    agent_name=resolved_agent.agent_name if resolved_agent else None,
                    required_capabilities_json=json.dumps(task.required_capabilities),
                    depends_on_json=json.dumps(task.depends_on),
                    priority=task.priority.value,
                    expected_output=task.expected_output,
                    state=initial_state,
                    max_retries=cfg.max_retries,
                )
            )

        # Transition INITIALIZING -> READY
        session.status = transition_execution_status(
            ExecutionStatus.INITIALIZING, ExecutionStatus.READY
        ).value
        session.current_stage = "ready"

        db.add(
            ExecutionEvent(
                event_id=f"evt_{uuid.uuid4().hex[:10]}",
                execution_id=execution_id,
                event_type="execution.created",
                message=f"Initialized execution session from approved plan '{plan_id}' ({len(plan_schema.tasks)} tasks).",
                payload_json=json.dumps({"plan_id": plan_id, "plan_version": plan_version}),
            )
        )

        db.commit()
        db.refresh(session)
        return session


plan_adapter = PlanIntegrationAdapter()
