from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ExecutionStatus(str, Enum):
    CREATED = "CREATED"
    INITIALIZING = "INITIALIZING"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    COMPLETED = "COMPLETED"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskExecutionState(str, Enum):
    PENDING = "PENDING"
    DEPENDENCY_CHECK = "DEPENDENCY_CHECK"
    READY = "READY"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    VALIDATING = "VALIDATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRY_PENDING = "RETRY_PENDING"
    BLOCKED = "BLOCKED"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    PAUSED = "PAUSED"
    CANCELLED = "CANCELLED"
    SKIPPED = "SKIPPED"


class MessageType(str, Enum):
    TASK_ASSIGNMENT = "TASK_ASSIGNMENT"
    TASK_RESULT = "TASK_RESULT"
    INFORMATION_REQUEST = "INFORMATION_REQUEST"
    INFORMATION_RESPONSE = "INFORMATION_RESPONSE"
    DEPENDENCY_UPDATE = "DEPENDENCY_UPDATE"
    TASK_BLOCKED = "TASK_BLOCKED"
    ERROR_REPORT = "ERROR_REPORT"
    HUMAN_ESCALATION = "HUMAN_ESCALATION"


class ExecutionConfig(BaseModel):
    max_concurrency: int = Field(default=3, ge=1, le=10)
    max_retries: int = Field(default=2, ge=0, le=5)
    task_timeout_seconds: int = Field(default=60, ge=5, le=600)
    use_llm: bool = True
    require_approval_for_sensitive_tools: bool = True


class ExecutionCreateRequest(BaseModel):
    config: ExecutionConfig = Field(default_factory=ExecutionConfig)


class ExecutionSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    execution_id: str
    source_plan_id: str
    plan_version: str
    original_objective: str
    status: ExecutionStatus
    current_stage: str
    total_tasks: int
    pending_tasks: int
    running_tasks: int
    completed_tasks: int
    failed_tasks: int
    blocked_tasks: int
    cancelled_tasks: int
    progress_percent: float = 0.0
    config: dict[str, Any] = Field(default_factory=dict)
    final_report_id: str | None = None
    error_summary: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ExecutionTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    task_execution_id: str
    execution_id: str
    plan_task_id: str
    description: str
    objective: str
    task_type: str
    agent_id: str | None = None
    agent_name: str | None = None
    required_capabilities: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    priority: str = "medium"
    expected_output: str = ""
    state: TaskExecutionState
    attempt_count: int = 0
    max_retries: int = 2
    error_message: str | None = None
    error_type: str | None = None
    output_summary: str | None = None
    structured_output: dict[str, Any] | None = None
    validation_passed: bool | None = None
    validation_errors: list[str] = Field(default_factory=list)
    duration_ms: int | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class ToolCallOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    tool_call_id: str
    execution_id: str
    task_execution_id: str
    agent_id: str
    tool_name: str
    sanitized_input: dict[str, Any] = Field(default_factory=dict)
    output_summary: str | None = None
    status: str
    duration_ms: int = 0
    error_details: str | None = None
    created_at: datetime


class AgentMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    message_id: str
    execution_id: str
    sender_agent_id: str
    receiver_agent_id: str
    related_task_id: str
    message_type: MessageType
    content: dict[str, Any] = Field(default_factory=dict)
    artifact_references: list[str] = Field(default_factory=list)
    created_at: datetime


class ExecutionEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    event_id: str
    execution_id: str
    task_execution_id: str | None = None
    event_type: str
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class TaskArtifactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    artifact_id: str
    execution_id: str
    task_execution_id: str
    agent_id: str
    file_name: str
    file_type: str
    size_bytes: int
    checksum_sha256: str
    source_references: list[str] = Field(default_factory=list)
    created_at: datetime


class ExecutionApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    approval_id: str
    execution_id: str
    task_execution_id: str
    agent_id: str
    proposed_action: str
    risk_level: str
    reason: str
    status: str
    reviewer: str | None = None
    decision_comment: str | None = None
    requested_at: datetime
    decided_at: datetime | None = None


class ExecutionApprovalDecision(BaseModel):
    reviewer: str = Field(default="Human Reviewer", min_length=1, max_length=100)
    comment: str = Field(default="", max_length=1000)


class ExecutionReportOut(BaseModel):
    report_id: str
    execution_id: str
    source_plan_id: str
    original_objective: str
    final_status: str
    executive_summary: str
    completed_tasks: list[dict[str, Any]] = Field(default_factory=list)
    failed_tasks: list[dict[str, Any]] = Field(default_factory=list)
    blocked_tasks: list[dict[str, Any]] = Field(default_factory=list)
    unassigned_tasks: list[dict[str, Any]] = Field(default_factory=list)
    agent_contributions: dict[str, Any] = Field(default_factory=dict)
    tool_usage_summary: dict[str, int] = Field(default_factory=dict)
    key_findings: list[str] = Field(default_factory=list)
    generated_artifacts: list[dict[str, Any]] = Field(default_factory=list)
    evidence_sources: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    duration_seconds: float = 0.0
    created_at: datetime
