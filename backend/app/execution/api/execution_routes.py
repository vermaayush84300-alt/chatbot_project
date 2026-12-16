import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.chief_of_staff import verify_write_access
from app.database.db import SessionLocal, get_db
from app.execution.agents.agent_registry_adapter import agent_registry_adapter
from app.execution.engine.execution_engine import execution_engine, sync_session_counts
from app.execution.engine.plan_adapter import plan_adapter
from app.execution.engine.state_machine import InvalidStateTransitionError, transition_execution_status, transition_task_state
from app.execution.models.execution_models import (
    AgentMessage,
    AgentRun,
    ExecutionApproval,
    ExecutionEvent,
    ExecutionMetric,
    ExecutionResult,
    ExecutionSession,
    ExecutionTask,
    SourceEvidence,
    TaskArtifact,
    ToolCall,
)
from app.execution.monitoring.event_manager import event_manager
from app.execution.schemas.execution import (
    AgentMessageOut,
    ExecutionApprovalDecision,
    ExecutionCreateRequest,
    ExecutionEventOut,
    ExecutionReportOut,
    ExecutionSessionOut,
    ExecutionStatus,
    ExecutionTaskOut,
    MessageType,
    TaskArtifactOut,
    TaskExecutionState,
    ToolCallOut,
)
from app.execution.services.report_service import report_service
from app.execution.tools.tool_registry import default_tool_registry

router = APIRouter(tags=["Module 2 - Execution Engine"])


def _session_to_out(s: ExecutionSession) -> ExecutionSessionOut:
    total = max(1, s.total_tasks)
    done = s.completed_tasks + s.failed_tasks + s.cancelled_tasks
    progress = round((done / total) * 100.0, 1) if s.total_tasks > 0 else 0.0
    return ExecutionSessionOut(
        execution_id=s.execution_id,
        source_plan_id=s.source_plan_id,
        plan_version=s.plan_version,
        original_objective=s.original_objective,
        status=ExecutionStatus(s.status),
        current_stage=s.current_stage,
        total_tasks=s.total_tasks,
        pending_tasks=s.pending_tasks,
        running_tasks=s.running_tasks,
        completed_tasks=s.completed_tasks,
        failed_tasks=s.failed_tasks,
        blocked_tasks=s.blocked_tasks,
        cancelled_tasks=s.cancelled_tasks,
        progress_percent=progress,
        config=json.loads(s.config_json or "{}"),
        final_report_id=s.final_report_id,
        error_summary=s.error_summary,
        started_at=s.started_at,
        ended_at=s.ended_at,
        created_at=s.created_at,
        updated_at=s.updated_at,
    )


def _task_to_out(t: ExecutionTask) -> ExecutionTaskOut:
    return ExecutionTaskOut(
        task_execution_id=t.task_execution_id,
        execution_id=t.execution_id,
        plan_task_id=t.plan_task_id,
        description=t.description,
        objective=t.objective,
        task_type=t.task_type,
        agent_id=t.agent_id,
        agent_name=t.agent_name,
        required_capabilities=json.loads(t.required_capabilities_json or "[]"),
        depends_on=json.loads(t.depends_on_json or "[]"),
        priority=t.priority,
        expected_output=t.expected_output,
        state=TaskExecutionState(t.state),
        attempt_count=t.attempt_count,
        max_retries=t.max_retries,
        error_message=t.error_message,
        error_type=t.error_type,
        output_summary=t.output_summary,
        structured_output=json.loads(t.structured_output_json) if t.structured_output_json else None,
        validation_passed=t.validation_passed,
        validation_errors=json.loads(t.validation_errors_json or "[]"),
        duration_ms=t.duration_ms,
        started_at=t.started_at,
        completed_at=t.completed_at,
    )


@router.post("/api/executions/from-plan/{plan_id}", response_model=ExecutionSessionOut, status_code=201, dependencies=[Depends(verify_write_access)])
def create_execution_from_plan(
    plan_id: str,
    payload: ExecutionCreateRequest | None = None,
    db: Session = Depends(get_db),
) -> ExecutionSessionOut:
    cfg = payload.config if payload else None
    session = plan_adapter.initialize_from_plan(db, plan_id, cfg)
    return _session_to_out(session)


@router.get("/api/executions", response_model=list[ExecutionSessionOut])
def list_executions(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ExecutionSessionOut]:
    rows = db.scalars(
        select(ExecutionSession).order_by(ExecutionSession.created_at.desc()).limit(limit)
    ).all()
    return [_session_to_out(r) for r in rows]


@router.get("/api/executions/analytics/summary")
def get_execution_analytics(db: Session = Depends(get_db)):
    sessions = db.scalars(select(ExecutionSession)).all()
    total_execs = len(sessions)
    by_status: dict[str, int] = {}
    for s in sessions:
        by_status[s.status] = by_status.get(s.status, 0) + 1
    total_tasks = int(db.scalar(select(func.count(ExecutionTask.task_execution_id))) or 0)
    total_tools = int(db.scalar(select(func.count(ToolCall.tool_call_id))) or 0)
    total_artifacts = int(db.scalar(select(func.count(TaskArtifact.artifact_id))) or 0)
    return {
        "total_executions": total_execs,
        "status_distribution": by_status,
        "total_tasks": total_tasks,
        "total_tool_calls": total_tools,
        "total_artifacts": total_artifacts,
    }


@router.get("/api/executions/{execution_id}", response_model=ExecutionSessionOut)
def get_execution(execution_id: str, db: Session = Depends(get_db)) -> ExecutionSessionOut:
    session = db.get(ExecutionSession, execution_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Execution '{execution_id}' not found.")
    return _session_to_out(session)


@router.post("/api/executions/{execution_id}/start", response_model=ExecutionSessionOut, dependencies=[Depends(verify_write_access)])
async def start_execution(execution_id: str, db: Session = Depends(get_db)) -> ExecutionSessionOut:
    session = db.get(ExecutionSession, execution_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Execution '{execution_id}' not found.")
    if session.status not in {ExecutionStatus.READY.value, ExecutionStatus.PAUSED.value}:
        raise HTTPException(status_code=409, detail=f"Execution in status '{session.status}' cannot be started.")

    bind = db.get_bind()
    factory = sessionmaker(bind=bind, autoflush=False, autocommit=False, expire_on_commit=False)
    asyncio.create_task(execution_engine.execute_session(execution_id, factory))
    await asyncio.sleep(0.05)
    db.refresh(session)
    return _session_to_out(session)


@router.post("/api/executions/{execution_id}/pause", response_model=ExecutionSessionOut, dependencies=[Depends(verify_write_access)])
def pause_execution(execution_id: str, db: Session = Depends(get_db)) -> ExecutionSessionOut:
    session = db.get(ExecutionSession, execution_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Execution '{execution_id}' not found.")
    try:
        session.status = transition_execution_status(
            ExecutionStatus(session.status), ExecutionStatus.PAUSED
        ).value
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    session.current_stage = "paused"
    event_manager.publish(db, execution_id, "execution.paused", "Execution paused by user.")
    db.commit()
    db.refresh(session)
    return _session_to_out(session)


@router.post("/api/executions/{execution_id}/resume", response_model=ExecutionSessionOut, dependencies=[Depends(verify_write_access)])
async def resume_execution(execution_id: str, db: Session = Depends(get_db)) -> ExecutionSessionOut:
    session = db.get(ExecutionSession, execution_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Execution '{execution_id}' not found.")
    if session.status != ExecutionStatus.PAUSED.value:
        raise HTTPException(status_code=409, detail="Only PAUSED executions can be resumed.")
    bind = db.get_bind()
    factory = sessionmaker(bind=bind, autoflush=False, autocommit=False, expire_on_commit=False)
    asyncio.create_task(execution_engine.execute_session(execution_id, factory))
    await asyncio.sleep(0.05)
    db.refresh(session)
    return _session_to_out(session)


@router.post("/api/executions/{execution_id}/cancel", response_model=ExecutionSessionOut, dependencies=[Depends(verify_write_access)])
def cancel_execution(execution_id: str, db: Session = Depends(get_db)) -> ExecutionSessionOut:
    session = db.get(ExecutionSession, execution_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Execution '{execution_id}' not found.")
    try:
        session.status = transition_execution_status(
            ExecutionStatus(session.status), ExecutionStatus.CANCELLED
        ).value
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    session.current_stage = "cancelled"
    session.ended_at = datetime.now(timezone.utc)
    tasks = db.scalars(select(ExecutionTask).where(ExecutionTask.execution_id == execution_id)).all()
    for t in tasks:
        if t.state not in {TaskExecutionState.COMPLETED.value, TaskExecutionState.FAILED.value}:
            t.state = TaskExecutionState.CANCELLED.value
    sync_session_counts(db, session)
    event_manager.publish(db, execution_id, "execution.cancelled", "Execution cancelled by user.")
    db.commit()
    db.refresh(session)
    return _session_to_out(session)


@router.get("/api/executions/{execution_id}/tasks", response_model=list[ExecutionTaskOut])
def list_execution_tasks(execution_id: str, db: Session = Depends(get_db)) -> list[ExecutionTaskOut]:
    rows = db.scalars(
        select(ExecutionTask)
        .where(ExecutionTask.execution_id == execution_id)
        .order_by(ExecutionTask.position)
    ).all()
    return [_task_to_out(r) for r in rows]


@router.get("/api/executions/{execution_id}/tasks/{task_id}", response_model=ExecutionTaskOut)
def get_execution_task(execution_id: str, task_id: str, db: Session = Depends(get_db)) -> ExecutionTaskOut:
    task = db.get(ExecutionTask, task_id)
    if not task or task.execution_id != execution_id:
        raise HTTPException(status_code=404, detail="Execution task not found.")
    return _task_to_out(task)


@router.post("/api/executions/{execution_id}/tasks/{task_id}/retry", response_model=ExecutionTaskOut, dependencies=[Depends(verify_write_access)])
def retry_execution_task(execution_id: str, task_id: str, db: Session = Depends(get_db)) -> ExecutionTaskOut:
    task = db.get(ExecutionTask, task_id)
    if not task or task.execution_id != execution_id:
        raise HTTPException(status_code=404, detail="Execution task not found.")
    if task.state not in {TaskExecutionState.FAILED.value, TaskExecutionState.BLOCKED.value}:
        raise HTTPException(status_code=409, detail=f"Task in state '{task.state}' cannot be retried.")
    task.state = TaskExecutionState.RETRY_PENDING.value
    task.error_message = None
    event_manager.publish(
        db, execution_id, "task.manual_retry", f"Manual retry requested for {task.plan_task_id}.", task.task_execution_id
    )
    db.commit()
    db.refresh(task)
    return _task_to_out(task)


@router.post("/api/executions/{execution_id}/tasks/{task_id}/approve", response_model=ExecutionTaskOut, dependencies=[Depends(verify_write_access)])
def approve_execution_task(
    execution_id: str,
    task_id: str,
    payload: ExecutionApprovalDecision | None = None,
    db: Session = Depends(get_db),
) -> ExecutionTaskOut:
    task = db.get(ExecutionTask, task_id)
    if not task or task.execution_id != execution_id:
        raise HTTPException(status_code=404, detail="Execution task not found.")
    if task.state != TaskExecutionState.WAITING_FOR_APPROVAL.value:
        raise HTTPException(status_code=409, detail="Task is not waiting for approval.")
    decision = payload or ExecutionApprovalDecision()
    task.state = transition_task_state(TaskExecutionState.WAITING_FOR_APPROVAL, TaskExecutionState.READY).value
    event_manager.publish(
        db, execution_id, "human.approval.received", f"Approved task {task.plan_task_id} by {decision.reviewer}.", task.task_execution_id
    )
    db.commit()
    db.refresh(task)
    return _task_to_out(task)


@router.post("/api/executions/{execution_id}/tasks/{task_id}/reject", response_model=ExecutionTaskOut, dependencies=[Depends(verify_write_access)])
def reject_execution_task(
    execution_id: str,
    task_id: str,
    payload: ExecutionApprovalDecision,
    db: Session = Depends(get_db),
) -> ExecutionTaskOut:
    task = db.get(ExecutionTask, task_id)
    if not task or task.execution_id != execution_id:
        raise HTTPException(status_code=404, detail="Execution task not found.")
    task.state = TaskExecutionState.FAILED.value
    task.error_message = f"Rejected by {payload.reviewer}: {payload.comment}"
    event_manager.publish(
        db, execution_id, "human.approval.rejected", task.error_message, task.task_execution_id
    )
    db.commit()
    db.refresh(task)
    return _task_to_out(task)


@router.get("/api/executions/{execution_id}/agents")
def list_execution_agents(execution_id: str, db: Session = Depends(get_db)):
    runs = db.scalars(select(AgentRun).where(AgentRun.execution_id == execution_id)).all()
    return [
        {
            "run_id": r.run_id,
            "task_execution_id": r.task_execution_id,
            "agent_id": r.agent_id,
            "lifecycle_state": r.lifecycle_state,
            "mode": r.mode,
            "summary": r.summary,
            "started_at": r.started_at,
            "ended_at": r.ended_at,
        }
        for r in runs
    ]


@router.get("/api/agents/available")
def list_available_agents(db: Session = Depends(get_db)):
    return agent_registry_adapter.list_available_agents(db)


@router.get("/api/tools")
def list_tools():
    return [
        {
            "tool_id": t.tool_id,
            "tool_name": t.tool_name,
            "description": t.description,
            "required_permissions": list(t.required_permissions),
            "timeout_seconds": t.timeout_seconds,
            "side_effect": t.side_effect,
            "requires_human_approval": t.requires_human_approval,
            "available": t.available,
        }
        for t in default_tool_registry.list_tools()
    ]


@router.get("/api/tools/{tool_id}")
def get_tool(tool_id: str):
    tool = default_tool_registry.get_tool(tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found.")
    t = tool.metadata
    return {
        "tool_id": t.tool_id,
        "tool_name": t.tool_name,
        "description": t.description,
        "required_permissions": list(t.required_permissions),
        "timeout_seconds": t.timeout_seconds,
        "side_effect": t.side_effect,
        "requires_human_approval": t.requires_human_approval,
        "available": t.available,
    }


@router.get("/api/executions/{execution_id}/tool-calls", response_model=list[ToolCallOut])
def list_tool_calls(execution_id: str, db: Session = Depends(get_db)) -> list[ToolCallOut]:
    rows = db.scalars(
        select(ToolCall).where(ToolCall.execution_id == execution_id).order_by(ToolCall.created_at)
    ).all()
    return [
        ToolCallOut(
            tool_call_id=r.tool_call_id,
            execution_id=r.execution_id,
            task_execution_id=r.task_execution_id,
            agent_id=r.agent_id,
            tool_name=r.tool_name,
            sanitized_input=json.loads(r.sanitized_input_json or "{}"),
            output_summary=r.output_summary,
            status=r.status,
            duration_ms=r.duration_ms,
            error_details=r.error_details,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/api/executions/{execution_id}/messages", response_model=list[AgentMessageOut])
def list_agent_messages(execution_id: str, db: Session = Depends(get_db)) -> list[AgentMessageOut]:
    rows = db.scalars(
        select(AgentMessage)
        .where(AgentMessage.execution_id == execution_id)
        .order_by(AgentMessage.created_at)
    ).all()
    return [
        AgentMessageOut(
            message_id=r.message_id,
            execution_id=r.execution_id,
            sender_agent_id=r.sender_agent_id,
            receiver_agent_id=r.receiver_agent_id,
            related_task_id=r.related_task_id,
            message_type=MessageType(r.message_type),
            content=json.loads(r.content_json or "{}"),
            artifact_references=json.loads(r.artifact_references_json or "[]"),
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/api/executions/{execution_id}/events", response_model=list[ExecutionEventOut])
def list_execution_events(
    execution_id: str,
    after_id: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ExecutionEventOut]:
    rows = db.scalars(
        select(ExecutionEvent)
        .where(ExecutionEvent.execution_id == execution_id, ExecutionEvent.id > after_id)
        .order_by(ExecutionEvent.id)
    ).all()
    return [
        ExecutionEventOut(
            id=r.id,
            event_id=r.event_id,
            execution_id=r.execution_id,
            task_execution_id=r.task_execution_id,
            event_type=r.event_type,
            message=r.message,
            payload=json.loads(r.payload_json or "{}"),
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.websocket("/api/executions/{execution_id}/stream")
async def stream_execution_events(websocket: WebSocket, execution_id: str):
    await websocket.accept()
    q = event_manager.subscribe(execution_id)
    try:
        while True:
            event_dict = await q.get()
            await websocket.send_json(event_dict)
    except WebSocketDisconnect:
        pass
    finally:
        event_manager.unsubscribe(execution_id, q)


@router.get("/api/executions/{execution_id}/artifacts", response_model=list[TaskArtifactOut])
def list_artifacts(execution_id: str, db: Session = Depends(get_db)) -> list[TaskArtifactOut]:
    rows = db.scalars(
        select(TaskArtifact).where(TaskArtifact.execution_id == execution_id)
    ).all()
    return [
        TaskArtifactOut(
            artifact_id=r.artifact_id,
            execution_id=r.execution_id,
            task_execution_id=r.task_execution_id,
            agent_id=r.agent_id,
            file_name=r.file_name,
            file_type=r.file_type,
            size_bytes=r.size_bytes,
            checksum_sha256=r.checksum_sha256,
            source_references=json.loads(r.source_references_json or "[]"),
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/api/artifacts/{artifact_id}/download")
def download_artifact(artifact_id: str, db: Session = Depends(get_db)):
    art = db.get(TaskArtifact, artifact_id)
    if not art:
        raise HTTPException(status_code=404, detail="Artifact not found.")
    path = Path(art.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Artifact file missing from storage.")
    return FileResponse(path=str(path), filename=art.file_name)


@router.get("/api/executions/{execution_id}/report", response_model=ExecutionReportOut)
def get_execution_report(execution_id: str, db: Session = Depends(get_db)) -> ExecutionReportOut:
    existing = db.scalar(
        select(ExecutionResult).where(ExecutionResult.execution_id == execution_id)
    )
    if existing:
        return ExecutionReportOut.model_validate_json(existing.report_json)
    session = db.get(ExecutionSession, execution_id)
    if not session:
        raise HTTPException(status_code=404, detail="Execution not found.")
    return report_service.generate_report(db, session)


@router.post("/api/executions/{execution_id}/report/regenerate", response_model=ExecutionReportOut, dependencies=[Depends(verify_write_access)])
def regenerate_execution_report(execution_id: str, db: Session = Depends(get_db)) -> ExecutionReportOut:
    session = db.get(ExecutionSession, execution_id)
    if not session:
        raise HTTPException(status_code=404, detail="Execution not found.")
    return report_service.generate_report(db, session)


@router.get("/api/executions/{execution_id}/evidence")
def list_execution_evidence(execution_id: str, db: Session = Depends(get_db)):
    rows = db.scalars(select(SourceEvidence).where(SourceEvidence.execution_id == execution_id)).all()
    return [
        {
            "source_id": r.source_id,
            "task_execution_id": r.task_execution_id,
            "agent_id": r.agent_id,
            "url": r.url,
            "title": r.title,
            "source_type": r.source_type,
            "verification_status": r.verification_status,
            "retrieved_at": r.retrieved_at,
        }
        for r in rows
    ]


@router.get("/api/executions/{execution_id}/metrics")
def get_execution_metrics(execution_id: str, db: Session = Depends(get_db)):
    metric = db.scalar(select(ExecutionMetric).where(ExecutionMetric.execution_id == execution_id))
    if not metric:
        raise HTTPException(status_code=404, detail="Metrics not computed yet for this execution.")
    return {
        "execution_id": metric.execution_id,
        "completion_rate": metric.completion_rate,
        "failure_rate": metric.failure_rate,
        "avg_task_duration_ms": metric.avg_task_duration_ms,
        "tool_invocation_count": metric.tool_invocation_count,
        "retry_count": metric.retry_count,
        "computed_at": metric.computed_at,
    }


@router.get("/api/approvals")
def list_pending_approvals(db: Session = Depends(get_db)):
    rows = db.scalars(select(ExecutionApproval).order_by(ExecutionApproval.requested_at.desc())).all()
    return [
        {
            "approval_id": r.approval_id,
            "execution_id": r.execution_id,
            "task_execution_id": r.task_execution_id,
            "agent_id": r.agent_id,
            "proposed_action": r.proposed_action,
            "risk_level": r.risk_level,
            "reason": r.reason,
            "status": r.status,
            "requested_at": r.requested_at,
        }
        for r in rows
    ]


@router.post("/api/executions/{execution_id}/tasks/{task_id}/reassign", response_model=ExecutionTaskOut, dependencies=[Depends(verify_write_access)])
def reassign_execution_task(
    execution_id: str,
    task_id: str,
    agent_id: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
) -> ExecutionTaskOut:
    task = db.get(ExecutionTask, task_id)
    if not task or task.execution_id != execution_id:
        raise HTTPException(status_code=404, detail="Execution task not found.")
    agent = agent_registry_adapter.resolve_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found in registry.")
    old_agent = task.agent_id
    task.agent_id = agent.agent_id
    task.agent_name = agent.agent_name
    event_manager.publish(
        db,
        execution_id,
        "task.reassigned",
        f"Reassigned task {task.plan_task_id} from '{old_agent}' to '{agent.agent_id}'.",
        task.task_execution_id,
    )
    db.commit()
    db.refresh(task)
    return _task_to_out(task)
