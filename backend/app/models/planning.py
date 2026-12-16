from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AgentRecord(Base):
    __tablename__ = "agents"

    agent_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    agent_name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text)
    capabilities_json: Mapped[str] = mapped_column(Text, default="[]")
    supported_task_types_json: Mapped[str] = mapped_column(Text, default="[]")
    required_input_json: Mapped[str] = mapped_column(Text, default="[]")
    expected_output: Mapped[str] = mapped_column(Text, default="")
    availability: Mapped[str] = mapped_column(String(20), default="active")
    permissions_json: Mapped[str] = mapped_column(Text, default='["planning"]')
    is_default: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PlanningRequestRecord(Base):
    __tablename__ = "planning_requests"

    request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    original_instruction: Mapped[str] = mapped_column(Text)
    domain: Mapped[str] = mapped_column(String(80), default="general_business")
    constraints_json: Mapped[str] = mapped_column(Text, default="[]")
    requirements_json: Mapped[str] = mapped_column(Text, default="[]")
    deliverables_json: Mapped[str] = mapped_column(Text, default="[]")
    missing_information_json: Mapped[str] = mapped_column(Text, default="[]")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    deadline: Mapped[str | None] = mapped_column(String(120), nullable=True)
    parsed_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    plans: Mapped[list["ExecutionPlanRecord"]] = relationship(back_populates="request", cascade="all, delete-orphan")


class ExecutionPlanRecord(Base):
    __tablename__ = "execution_plans"

    plan_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(ForeignKey("planning_requests.request_id", ondelete="CASCADE"), index=True)
    goal: Mapped[str] = mapped_column(Text)
    domain: Mapped[str] = mapped_column(String(80), default="general_business")
    summary: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="plan_created", index=True)
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    deadline: Mapped[str | None] = mapped_column(String(120), nullable=True)
    constraints_json: Mapped[str] = mapped_column(Text, default="[]")
    requirements_json: Mapped[str] = mapped_column(Text, default="[]")
    deliverables_json: Mapped[str] = mapped_column(Text, default="[]")
    missing_information_json: Mapped[str] = mapped_column(Text, default="[]")
    execution_order_json: Mapped[str] = mapped_column(Text, default="[]")
    parallel_groups_json: Mapped[str] = mapped_column(Text, default="[]")
    blocked_tasks_json: Mapped[str] = mapped_column(Text, default="[]")
    dag_valid: Mapped[bool] = mapped_column(Boolean, default=True)
    validation_errors_json: Mapped[str] = mapped_column(Text, default="[]")
    approval_required: Mapped[bool] = mapped_column(Boolean, default=True)
    planner_mode: Mapped[str] = mapped_column(String(40), default="deterministic_fallback")
    llm_provider: Mapped[str] = mapped_column(String(40), default="fallback")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    request: Mapped["PlanningRequestRecord"] = relationship(back_populates="plans")
    tasks: Mapped[list["TaskRecord"]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="TaskRecord.position",
    )
    dependencies: Mapped[list["TaskDependencyRecord"]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
    )
    approval_records: Mapped[list["ApprovalRecord"]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="ApprovalRecord.decided_at.desc()",
    )


class TaskRecord(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("execution_plans.plan_id", ondelete="CASCADE"), index=True)
    task_id: Mapped[str] = mapped_column(String(32), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str] = mapped_column(Text)
    objective: Mapped[str] = mapped_column(Text, default="")
    task_type: Mapped[str] = mapped_column(String(80), default="general")
    assigned_agent: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    assigned_agent_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    assignment_explanation: Mapped[str] = mapped_column(Text, default="")
    missing_capabilities_json: Mapped[str] = mapped_column(Text, default="[]")
    human_intervention_required: Mapped[bool] = mapped_column(Boolean, default=False)
    required_capabilities_json: Mapped[str] = mapped_column(Text, default="[]")
    required_inputs_json: Mapped[str] = mapped_column(Text, default="[]")
    expected_output: Mapped[str] = mapped_column(Text, default="")
    depends_on_json: Mapped[str] = mapped_column(Text, default="[]")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    complexity: Mapped[str] = mapped_column(String(20), default="medium")
    validation_criteria_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(30), default="pending")

    plan: Mapped["ExecutionPlanRecord"] = relationship(back_populates="tasks")


class TaskDependencyRecord(Base):
    __tablename__ = "dependencies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("execution_plans.plan_id", ondelete="CASCADE"), index=True)
    upstream_task_id: Mapped[str] = mapped_column(String(32))
    downstream_task_id: Mapped[str] = mapped_column(String(32))

    plan: Mapped["ExecutionPlanRecord"] = relationship(back_populates="dependencies")


class ApprovalRecord(Base):
    __tablename__ = "approval_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("execution_plans.plan_id", ondelete="CASCADE"), index=True)
    decision: Mapped[str] = mapped_column(String(30))
    reviewer: Mapped[str] = mapped_column(String(100), default="Human Reviewer")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    plan: Mapped["ExecutionPlanRecord"] = relationship(back_populates="approval_records")
