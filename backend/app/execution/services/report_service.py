import json
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.execution.models.execution_models import (
    ExecutionMetric,
    ExecutionResult,
    ExecutionSession,
    ExecutionTask,
    TaskArtifact,
    ToolCall,
)
from app.execution.schemas.execution import ExecutionReportOut, TaskExecutionState


class ReportService:
    """Aggregates task results, artifacts, tool usage, and limitations into an ExecutionReport."""

    def generate_report(self, db: Session, session: ExecutionSession) -> ExecutionReportOut:
        tasks = db.scalars(
            select(ExecutionTask)
            .where(ExecutionTask.execution_id == session.execution_id)
            .order_by(ExecutionTask.position)
        ).all()
        tool_calls = db.scalars(
            select(ToolCall).where(ToolCall.execution_id == session.execution_id)
        ).all()
        artifacts = db.scalars(
            select(TaskArtifact).where(TaskArtifact.execution_id == session.execution_id)
        ).all()

        completed, failed, blocked, unassigned = [], [], [], []
        agent_contributions: dict[str, list[str]] = {}
        key_findings: list[str] = []
        durations: list[int] = []
        retry_total = 0

        for t in tasks:
            retry_total += max(0, (t.attempt_count or 1) - 1) if t.attempt_count else 0
            if t.duration_ms is not None:
                durations.append(t.duration_ms)
            item = {
                "plan_task_id": t.plan_task_id,
                "description": t.description,
                "agent_id": t.agent_id,
                "state": t.state,
                "summary": t.output_summary,
                "error": t.error_message,
            }
            if t.state == TaskExecutionState.COMPLETED.value:
                completed.append(item)
                if t.agent_id:
                    agent_contributions.setdefault(t.agent_id, []).append(t.output_summary or t.description)
                if t.output_summary:
                    key_findings.append(f"[{t.plan_task_id}] {t.output_summary}")
            elif t.state == TaskExecutionState.FAILED.value:
                failed.append(item)
            elif t.state == TaskExecutionState.BLOCKED.value:
                blocked.append(item)
            elif not t.agent_id:
                unassigned.append(item)

        tool_usage: dict[str, int] = {}
        for tc in tool_calls:
            tool_usage[tc.tool_name] = tool_usage.get(tc.tool_name, 0) + 1

        duration_sec = 0.0
        if session.started_at and session.ended_at:
            duration_sec = max(0.0, (session.ended_at - session.started_at).total_seconds())

        exec_summary = (
            f"Execution '{session.execution_id}' finished with status {session.status}. "
            f"{len(completed)}/{len(tasks)} tasks completed, {len(failed)} failed, {len(blocked)} blocked."
        )

        report_id = session.final_report_id or f"rep_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc)
        report_out = ExecutionReportOut(
            report_id=report_id,
            execution_id=session.execution_id,
            source_plan_id=session.source_plan_id,
            original_objective=session.original_objective,
            final_status=session.status,
            executive_summary=exec_summary,
            completed_tasks=completed,
            failed_tasks=failed,
            blocked_tasks=blocked,
            unassigned_tasks=unassigned,
            agent_contributions=agent_contributions,
            tool_usage_summary=tool_usage,
            key_findings=key_findings,
            generated_artifacts=[
                {
                    "artifact_id": a.artifact_id,
                    "file_name": a.file_name,
                    "file_type": a.file_type,
                    "size_bytes": a.size_bytes,
                }
                for a in artifacts
            ],
            evidence_sources=[],
            assumptions=["Outputs reflect configured LLM or deterministic test-agent mode."],
            limitations=(
                ["Some tasks failed or were blocked; review failed_tasks for details."]
                if (failed or blocked)
                else []
            ),
            recommendations=["Review generated artifacts before downstream business action."],
            duration_seconds=round(duration_sec, 3),
            created_at=now,
        )

        existing = db.scalar(
            select(ExecutionResult).where(ExecutionResult.execution_id == session.execution_id)
        )
        if existing:
            existing.final_status = session.status
            existing.executive_summary = exec_summary
            existing.report_json = report_out.model_dump_json()
            existing.duration_seconds = report_out.duration_seconds
        else:
            db.add(
                ExecutionResult(
                    report_id=report_id,
                    execution_id=session.execution_id,
                    final_status=session.status,
                    executive_summary=exec_summary,
                    report_json=report_out.model_dump_json(),
                    duration_seconds=report_out.duration_seconds,
                )
            )

        session.final_report_id = report_id

        # Persist ExecutionMetric
        total = max(1, len(tasks))
        existing_metric = db.scalar(
            select(ExecutionMetric).where(ExecutionMetric.execution_id == session.execution_id)
        )
        avg_dur = (sum(durations) / len(durations)) if durations else 0.0
        if existing_metric:
            existing_metric.completion_rate = len(completed) / total
            existing_metric.failure_rate = len(failed) / total
            existing_metric.avg_task_duration_ms = avg_dur
            existing_metric.tool_invocation_count = len(tool_calls)
            existing_metric.retry_count = retry_total
        else:
            db.add(
                ExecutionMetric(
                    execution_id=session.execution_id,
                    completion_rate=len(completed) / total,
                    failure_rate=len(failed) / total,
                    avg_task_duration_ms=avg_dur,
                    tool_invocation_count=len(tool_calls),
                    retry_count=retry_total,
                )
            )
        db.commit()
        return report_out


report_service = ReportService()
