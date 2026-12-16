from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExecutionSession(Base):
    __tablename__ = "execution_sessions"

    execution_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_plan_id: Mapped[str] = mapped_column(
        ForeignKey("execution_plans.plan_id", ondelete="RESTRICT"), index=True
    )
    plan_version: Mapped[str] = mapped_column(String(64))
    original_objective: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="CREATED", index=True)
    current_stage: Mapped[str] = mapped_column(String(64), default="created")
    total_tasks: Mapped[int] = mapped_column(Integer, default=0)
    pending_tasks: Mapped[int] = mapped_column(Integer, default=0)
    running_tasks: Mapped[int] = mapped_column(Integer, default=0)
    completed_tasks: Mapped[int] = mapped_column(Integer, default=0)
    failed_tasks: Mapped[int] = mapped_column(Integer, default=0)
    blocked_tasks: Mapped[int] = mapped_column(Integer, default=0)
    cancelled_tasks: Mapped[int] = mapped_column(Integer, default=0)
    config_json: Mapped[str] = mapped_column(Text, default="{}")
    final_report_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    tasks: Mapped[list["ExecutionTask"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="ExecutionTask.position"
    )
    events: Mapped[list["ExecutionEvent"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="ExecutionEvent.id"
    )
    artifacts: Mapped[list["TaskArtifact"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ExecutionTask(Base):
    __tablename__ = "execution_tasks"

    task_execution_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    plan_task_id: Mapped[str] = mapped_column(String(32), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str] = mapped_column(Text)
    objective: Mapped[str] = mapped_column(Text, default="")
    task_type: Mapped[str] = mapped_column(String(80), default="general")
    agent_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    agent_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    required_capabilities_json: Mapped[str] = mapped_column(Text, default="[]")
    depends_on_json: Mapped[str] = mapped_column(Text, default="[]")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    expected_output: Mapped[str] = mapped_column(Text, default="")
    state: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=2)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_output_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    validation_passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    validation_errors_json: Mapped[str] = mapped_column(Text, default="[]")
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    session: Mapped["ExecutionSession"] = relationship(back_populates="tasks")


class AgentRun(Base):
    __tablename__ = "agent_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    task_execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_tasks.task_execution_id", ondelete="CASCADE"), index=True
    )
    agent_id: Mapped[str] = mapped_column(String(64), index=True)
    lifecycle_state: Mapped[str] = mapped_column(String(32), default="INITIALIZED")
    mode: Mapped[str] = mapped_column(String(40), default="deterministic_test_agent")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ToolCall(Base):
    __tablename__ = "tool_calls"

    tool_call_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    task_execution_id: Mapped[str] = mapped_column(String(64), index=True)
    agent_id: Mapped[str] = mapped_column(String(64), index=True)
    tool_name: Mapped[str] = mapped_column(String(80), index=True)
    sanitized_input_json: Mapped[str] = mapped_column(Text, default="{}")
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="success")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AgentMessage(Base):
    __tablename__ = "agent_messages"

    message_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    sender_agent_id: Mapped[str] = mapped_column(String(64))
    receiver_agent_id: Mapped[str] = mapped_column(String(64))
    related_task_id: Mapped[str] = mapped_column(String(64), index=True)
    message_type: Mapped[str] = mapped_column(String(40))
    content_json: Mapped[str] = mapped_column(Text, default="{}")
    artifact_references_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExecutionEvent(Base):
    __tablename__ = "execution_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    task_execution_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    message: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped["ExecutionSession"] = relationship(back_populates="events")


class TaskArtifact(Base):
    __tablename__ = "task_artifacts"

    artifact_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    task_execution_id: Mapped[str] = mapped_column(String(64), index=True)
    agent_id: Mapped[str] = mapped_column(String(64))
    file_name: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(40))
    storage_path: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    checksum_sha256: Mapped[str] = mapped_column(String(64))
    source_references_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped["ExecutionSession"] = relationship(back_populates="artifacts")


class ExecutionResult(Base):
    __tablename__ = "execution_results"

    report_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), unique=True, index=True
    )
    final_status: Mapped[str] = mapped_column(String(32))
    executive_summary: Mapped[str] = mapped_column(Text)
    report_json: Mapped[str] = mapped_column(Text)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExecutionApproval(Base):
    __tablename__ = "execution_approvals"

    approval_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    task_execution_id: Mapped[str] = mapped_column(String(64), index=True)
    agent_id: Mapped[str] = mapped_column(String(64))
    proposed_action: Mapped[str] = mapped_column(Text)
    risk_level: Mapped[str] = mapped_column(String(24), default="high")
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    reviewer: Mapped[str | None] = mapped_column(String(100), nullable=True)
    decision_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExecutionMetric(Base):
    __tablename__ = "execution_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), unique=True, index=True
    )
    completion_rate: Mapped[float] = mapped_column(Float, default=0.0)
    failure_rate: Mapped[float] = mapped_column(Float, default=0.0)
    avg_task_duration_ms: Mapped[float] = mapped_column(Float, default=0.0)
    tool_invocation_count: Mapped[int] = mapped_column(Integer, default=0)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SourceEvidence(Base):
    __tablename__ = "source_evidence"

    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    task_execution_id: Mapped[str] = mapped_column(String(64), index=True)
    agent_id: Mapped[str] = mapped_column(String(64))
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    source_type: Mapped[str] = mapped_column(String(40), default="tool_output")
    verification_status: Mapped[str] = mapped_column(String(32), default="unverified")
    extracted_info: Mapped[str] = mapped_column(Text, default="")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class QualityReview(Base):
    __tablename__ = "quality_reviews"

    review_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    task_execution_id: Mapped[str] = mapped_column(String(64), index=True)
    reviewer_agent_id: Mapped[str] = mapped_column(String(64), default="quality_assurance")
    verdict: Mapped[str] = mapped_column(String(32))  # APPROVED | NEEDS_REVISION | REJECTED | HUMAN_REVIEW_REQUIRED
    feedback: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExecutionCheckpoint(Base):
    __tablename__ = "execution_checkpoints"

    checkpoint_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("execution_sessions.execution_id", ondelete="CASCADE"), index=True
    )
    stage: Mapped[str] = mapped_column(String(64))
    completed_task_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
