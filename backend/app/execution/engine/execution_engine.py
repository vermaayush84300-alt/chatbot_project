import asyncio
import json
import time
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.execution.agents.agent_factory import agent_factory
from app.execution.engine.state_machine import transition_execution_status, transition_task_state
from app.execution.memory.context_manager import context_manager
from app.execution.models.execution_models import AgentRun, ExecutionSession, ExecutionTask
from app.execution.monitoring.event_manager import event_manager
from app.execution.scheduler.task_scheduler import task_scheduler
from app.execution.schemas.execution import (
    ExecutionConfig,
    ExecutionStatus,
    MessageType,
    TaskExecutionState,
)
from app.execution.services.report_service import report_service
from app.execution.tools.tool_registry import tool_executor
from app.execution.validation.output_validator import output_validator


def sync_session_counts(db: Session, session: ExecutionSession) -> None:
    tasks = db.scalars(
        select(ExecutionTask).where(ExecutionTask.execution_id == session.execution_id)
    ).all()
    session.total_tasks = len(tasks)
    session.pending_tasks = sum(
        1 for t in tasks if t.state in {TaskExecutionState.PENDING.value, TaskExecutionState.READY.value, TaskExecutionState.QUEUED.value, TaskExecutionState.RETRY_PENDING.value}
    )
    session.running_tasks = sum(
        1 for t in tasks if t.state in {TaskExecutionState.RUNNING.value, TaskExecutionState.VALIDATING.value}
    )
    session.completed_tasks = sum(1 for t in tasks if t.state == TaskExecutionState.COMPLETED.value)
    session.failed_tasks = sum(1 for t in tasks if t.state == TaskExecutionState.FAILED.value)
    session.blocked_tasks = sum(1 for t in tasks if t.state == TaskExecutionState.BLOCKED.value)
    session.cancelled_tasks = sum(1 for t in tasks if t.state == TaskExecutionState.CANCELLED.value)


class ExecutionEngine:
    """Central asynchronous multi-agent execution engine."""

    async def execute_session(self, execution_id: str, session_factory: sessionmaker) -> None:
        with session_factory() as db:
            session = db.get(ExecutionSession, execution_id)
            if not session:
                return
            cfg = ExecutionConfig.model_validate_json(session.config_json or "{}")
            if session.status in {ExecutionStatus.READY.value, ExecutionStatus.PAUSED.value}:
                session.status = transition_execution_status(
                    ExecutionStatus(session.status), ExecutionStatus.RUNNING
                ).value
                if not session.started_at:
                    session.started_at = datetime.now(timezone.utc)
                session.current_stage = "running"
                event_manager.publish(db, execution_id, "execution.started", "Execution started.")
                db.commit()

        semaphore = asyncio.Semaphore(cfg.max_concurrency)

        while True:
            with session_factory() as db:
                session = db.get(ExecutionSession, execution_id)
                if not session:
                    return
                if session.status in {
                    ExecutionStatus.PAUSED.value,
                    ExecutionStatus.CANCELLED.value,
                    ExecutionStatus.COMPLETED.value,
                    ExecutionStatus.PARTIALLY_COMPLETED.value,
                    ExecutionStatus.FAILED.value,
                }:
                    return

                tasks = db.scalars(
                    select(ExecutionTask)
                    .where(ExecutionTask.execution_id == execution_id)
                    .order_by(ExecutionTask.position)
                ).all()

                decision = task_scheduler.evaluate_tasks(tasks)
                for blocked_task, reason in decision.newly_blocked_tasks:
                    event_manager.publish(
                        db,
                        execution_id,
                        "dependency.blocked",
                        reason,
                        task_execution_id=blocked_task.task_execution_id,
                    )
                    context_manager.send_message(
                        db,
                        execution_id,
                        sender_agent_id="chief_of_staff",
                        receiver_agent_id=blocked_task.agent_id or "human",
                        related_task_id=blocked_task.plan_task_id,
                        message_type=MessageType.TASK_BLOCKED,
                        content={"reason": reason},
                    )

                sync_session_counts(db, session)
                db.commit()

                ready_to_run = [
                    t for t in decision.ready_tasks if task_scheduler.try_acquire(t.task_execution_id)
                ]

                if not ready_to_run:
                    # Check if any tasks are still running or waiting for approval
                    waiting_approval = any(
                        t.state == TaskExecutionState.WAITING_FOR_APPROVAL.value for t in tasks
                    )
                    still_running = any(
                        t.state in {TaskExecutionState.RUNNING.value, TaskExecutionState.VALIDATING.value}
                        for t in tasks
                    )
                    if still_running:
                        await asyncio.sleep(0.05)
                        continue
                    if waiting_approval:
                        session.status = transition_execution_status(
                            ExecutionStatus(session.status), ExecutionStatus.WAITING_FOR_APPROVAL
                        ).value
                        session.current_stage = "waiting_for_approval"
                        event_manager.publish(
                            db, execution_id, "human.approval.requested", "Execution waiting for human approval."
                        )
                        db.commit()
                        return

                    # Finalize execution
                    self._finalize_session(db, session, tasks)
                    return

                ready_ids = [t.task_execution_id for t in ready_to_run]

            async def _run_one(tid: str) -> None:
                async with semaphore:
                    try:
                        await asyncio.to_thread(
                            self._execute_single_task_sync, tid, session_factory, cfg
                        )
                    finally:
                        task_scheduler.release(tid)

            await asyncio.gather(*(_run_one(tid) for tid in ready_ids))

    def _execute_single_task_sync(
        self, task_execution_id: str, session_factory: sessionmaker, cfg: ExecutionConfig
    ) -> None:
        with session_factory() as db:
            task = db.get(ExecutionTask, task_execution_id)
            if not task:
                return
            session = db.get(ExecutionSession, task.execution_id)
            if not session or session.status in {
                ExecutionStatus.PAUSED.value,
                ExecutionStatus.CANCELLED.value,
            }:
                return

            if not task.agent_id:
                task.state = TaskExecutionState.WAITING_FOR_APPROVAL.value
                task.error_message = "No agent assigned; human intervention required."
                db.commit()
                return

            task.state = transition_task_state(
                TaskExecutionState(task.state), TaskExecutionState.RUNNING
            ).value
            task.attempt_count += 1
            task.started_at = datetime.now(timezone.utc)
            event_manager.publish(
                db,
                session.execution_id,
                "task.started",
                f"Started task {task.plan_task_id} with agent {task.agent_id}.",
                task_execution_id=task.task_execution_id,
            )
            context_manager.send_message(
                db,
                session.execution_id,
                sender_agent_id="chief_of_staff",
                receiver_agent_id=task.agent_id,
                related_task_id=task.plan_task_id,
                message_type=MessageType.TASK_ASSIGNMENT,
                content={"description": task.description, "expected_output": task.expected_output},
            )
            db.commit()

            agent = agent_factory.create(task.agent_id)
            run_record = AgentRun(
                run_id=f"run_{uuid.uuid4().hex[:10]}",
                execution_id=session.execution_id,
                task_execution_id=task.task_execution_id,
                agent_id=task.agent_id,
                lifecycle_state="EXECUTING",
            )
            db.add(run_record)
            db.commit()

            def _tool_exec(tool_id: str, params: dict):
                return tool_executor.invoke(
                    db=db,
                    execution_id=session.execution_id,
                    task_execution_id=task.task_execution_id,
                    agent_id=task.agent_id or "unknown",
                    allowed_tools=agent.allowed_tools,
                    tool_id=tool_id,
                    params=params,
                )

            ctx = context_manager.build_task_context(
                db=db,
                session=session,
                task=task,
                tool_executor_fn=_tool_exec,
                use_llm=cfg.use_llm,
            )

            t0 = time.perf_counter()
            result = agent.run(ctx)
            duration_ms = int((time.perf_counter() - t0) * 1000)

            task.state = transition_task_state(
                TaskExecutionState.RUNNING, TaskExecutionState.VALIDATING
            ).value
            validation = output_validator.validate(result)

            run_record.lifecycle_state = agent.lifecycle_state.value
            run_record.mode = result.mode
            run_record.summary = result.summary
            run_record.ended_at = datetime.now(timezone.utc)

            if validation.passed:
                task.state = transition_task_state(
                    TaskExecutionState.VALIDATING, TaskExecutionState.COMPLETED
                ).value
                task.validation_passed = True
                task.validation_errors_json = "[]"
                task.output_summary = result.summary
                task.structured_output_json = json.dumps(result.structured_output)
                task.duration_ms = duration_ms
                task.completed_at = datetime.now(timezone.utc)
                task.error_message = None

                context_manager.send_message(
                    db,
                    session.execution_id,
                    sender_agent_id=task.agent_id,
                    receiver_agent_id="chief_of_staff",
                    related_task_id=task.plan_task_id,
                    message_type=MessageType.TASK_RESULT,
                    content={"summary": result.summary},
                    artifact_references=result.artifact_references,
                )
                event_manager.publish(
                    db,
                    session.execution_id,
                    "task.completed",
                    f"Completed task {task.plan_task_id} ({duration_ms}ms).",
                    task_execution_id=task.task_execution_id,
                )
            else:
                task.validation_passed = False
                task.validation_errors_json = json.dumps(validation.errors)
                err_msg = "; ".join(validation.errors)
                task.error_message = err_msg
                task.error_type = "validation_or_execution_error"
                task.duration_ms = duration_ms
                task.state = transition_task_state(
                    TaskExecutionState.VALIDATING, TaskExecutionState.FAILED
                ).value
                if task.attempt_count <= task.max_retries:
                    task.state = transition_task_state(
                        TaskExecutionState.FAILED, TaskExecutionState.RETRY_PENDING
                    ).value
                    event_manager.publish(
                        db,
                        session.execution_id,
                        "task.retry_scheduled",
                        f"Task {task.plan_task_id} failed; retry {task.attempt_count}/{task.max_retries} scheduled.",
                        task_execution_id=task.task_execution_id,
                    )
                else:
                    event_manager.publish(
                        db,
                        session.execution_id,
                        "task.failed",
                        f"Task {task.plan_task_id} failed permanently: {err_msg}",
                        task_execution_id=task.task_execution_id,
                    )

            sync_session_counts(db, session)
            db.commit()

    def _finalize_session(
        self, db: Session, session: ExecutionSession, tasks: list[ExecutionTask]
    ) -> None:
        sync_session_counts(db, session)
        completed = session.completed_tasks
        failed = session.failed_tasks + session.blocked_tasks
        if failed == 0 and completed == len(tasks):
            target = ExecutionStatus.COMPLETED
        elif completed > 0 and failed > 0:
            target = ExecutionStatus.PARTIALLY_COMPLETED
        else:
            target = ExecutionStatus.FAILED

        session.status = transition_execution_status(ExecutionStatus(session.status), target).value
        session.current_stage = "completed"
        session.ended_at = datetime.now(timezone.utc)
        event_manager.publish(
            db,
            session.execution_id,
            "execution.completed",
            f"Execution finished with status {session.status}.",
        )
        db.commit()
        report_service.generate_report(db, session)


execution_engine = ExecutionEngine()
