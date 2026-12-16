import json
import uuid
from typing import Any
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.execution.agents.base_agent import AgentContext
from app.execution.models.execution_models import AgentMessage, ExecutionSession, ExecutionTask
from app.execution.schemas.execution import MessageType

MAX_MESSAGES_PER_EXECUTION = 200


class ContextAndMessageManager:
    """Builds isolated execution-scoped context and persists bounded agent-to-agent messages."""

    def build_task_context(
        self,
        db: Session,
        session: ExecutionSession,
        task: ExecutionTask,
        tool_executor_fn: Any,
        use_llm: bool = True,
    ) -> AgentContext:
        deps: list[str] = json.loads(task.depends_on_json or "[]")
        upstream_outputs: dict[str, Any] = {}
        if deps:
            upstream_tasks = db.scalars(
                select(ExecutionTask).where(
                    ExecutionTask.execution_id == session.execution_id,
                    ExecutionTask.plan_task_id.in_(deps),
                )
            ).all()
            for ut in upstream_tasks:
                upstream_outputs[ut.plan_task_id] = {
                    "agent_id": ut.agent_id,
                    "summary": ut.output_summary or "",
                    "structured_output": json.loads(ut.structured_output_json or "{}"),
                }

        return AgentContext(
            execution_id=session.execution_id,
            task_execution_id=task.task_execution_id,
            plan_task_id=task.plan_task_id,
            original_objective=session.original_objective,
            task_description=task.description,
            task_objective=task.objective,
            expected_output=task.expected_output,
            upstream_outputs=upstream_outputs,
            tool_executor=tool_executor_fn,
            use_llm=use_llm,
        )

    def send_message(
        self,
        db: Session,
        execution_id: str,
        sender_agent_id: str,
        receiver_agent_id: str,
        related_task_id: str,
        message_type: MessageType,
        content: dict[str, Any],
        artifact_references: list[str] | None = None,
    ) -> AgentMessage | None:
        count = int(
            db.scalar(
                select(func.count(AgentMessage.message_id)).where(
                    AgentMessage.execution_id == execution_id
                )
            )
            or 0
        )
        if count >= MAX_MESSAGES_PER_EXECUTION:
            return None

        msg = AgentMessage(
            message_id=f"msg_{uuid.uuid4().hex[:10]}",
            execution_id=execution_id,
            sender_agent_id=sender_agent_id,
            receiver_agent_id=receiver_agent_id,
            related_task_id=related_task_id,
            message_type=message_type.value,
            content_json=json.dumps(content),
            artifact_references_json=json.dumps(artifact_references or []),
        )
        db.add(msg)
        db.flush()
        return msg


context_manager = ContextAndMessageManager()
