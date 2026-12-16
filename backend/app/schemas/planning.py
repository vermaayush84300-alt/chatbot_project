from datetime import datetime
from enum import Enum
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Priority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


class PlanStatus(str, Enum):
    plan_created = "plan_created"
    edited = "edited"
    approved = "approved"
    rejected = "rejected"
    invalid = "invalid"


class AgentAvailability(str, Enum):
    active = "active"
    inactive = "inactive"
    busy = "busy"


class AgentDefinition(BaseModel):
    agent_id: str = Field(min_length=2, max_length=64)
    agent_name: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=5, max_length=1000)
    capabilities: list[str] = Field(min_length=1)
    supported_task_types: list[str] = Field(default_factory=list)
    required_input: list[str] = Field(default_factory=list)
    expected_output: str = Field(default="Structured task deliverable")
    availability: AgentAvailability = AgentAvailability.active
    permissions: list[str] = Field(default_factory=lambda: ["planning"])
    assigned_task_count: int = 0


class AgentCreateRequest(BaseModel):
    agent_id: str | None = Field(default=None, max_length=64)
    agent_name: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=5, max_length=1000)
    capabilities: list[str] = Field(min_length=1)
    supported_task_types: list[str] = Field(default_factory=list)
    required_input: list[str] = Field(default_factory=list)
    expected_output: str = Field(default="Structured task deliverable")
    availability: AgentAvailability = AgentAvailability.active
    permissions: list[str] = Field(default_factory=lambda: ["planning"])


class AgentUpdateRequest(BaseModel):
    agent_name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, min_length=5, max_length=1000)
    capabilities: list[str] | None = None
    supported_task_types: list[str] | None = None
    required_input: list[str] | None = None
    expected_output: str | None = None
    availability: AgentAvailability | None = None
    permissions: list[str] | None = None


class ParsedInstruction(BaseModel):
    original_instruction: str
    main_goal: str
    domain: str = "general_business"
    requirements: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    requested_deliverables: list[str] = Field(default_factory=list)
    number_of_competitors: int | None = None
    required_capabilities: list[str] = Field(default_factory=list)
    priority: Priority = Priority.medium
    deadline: str | None = None
    missing_information: list[str] = Field(default_factory=list)
    complexity: Literal["simple", "moderate", "complex"] = "moderate"
    source: Literal["llm", "deterministic_fallback"] = "deterministic_fallback"
    reasoning_note: str = ""


class ExtractedGoal(BaseModel):
    main_goal: str
    domain: str
    success_criteria: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    key_entities: dict[str, Any] = Field(default_factory=dict)


class TaskNode(BaseModel):
    task_id: str = Field(min_length=1, max_length=32)
    description: str = Field(min_length=3, max_length=1000)
    objective: str = Field(default="", max_length=500)
    task_type: str = Field(default="general", max_length=80)
    assigned_agent: str | None = None
    assigned_agent_name: str | None = None
    assignment_explanation: str = ""
    missing_capabilities: list[str] = Field(default_factory=list)
    human_intervention_required: bool = False
    required_capabilities: list[str] = Field(default_factory=list)
    required_inputs: list[str] = Field(default_factory=list)
    expected_output: str = Field(default="Task output")
    depends_on: list[str] = Field(default_factory=list)
    priority: Priority = Priority.medium
    complexity: Literal["low", "medium", "high"] = "medium"
    validation_criteria: list[str] = Field(default_factory=list)
    status: Literal["pending", "blocked", "ready", "unassigned"] = "pending"


class PlanCreateRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=6000)
    constraints: list[str] = Field(default_factory=list, max_length=30)
    priority: Priority | None = None
    deadline: str | None = Field(default=None, max_length=120)
    use_llm: bool = True

    @field_validator("instruction")
    @classmethod
    def check_non_blank_instruction(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Instruction cannot be empty or whitespace.")
        return cleaned


class TaskEditInput(BaseModel):
    task_id: str = Field(min_length=1, max_length=32)
    description: str = Field(min_length=3, max_length=1000)
    objective: str = ""
    task_type: str = "general"
    assigned_agent: str | None = None
    required_capabilities: list[str] = Field(default_factory=list)
    required_inputs: list[str] = Field(default_factory=list)
    expected_output: str = "Task output"
    depends_on: list[str] = Field(default_factory=list)
    priority: Priority = Priority.medium
    complexity: Literal["low", "medium", "high"] = "medium"
    validation_criteria: list[str] = Field(default_factory=list)


class PlanUpdateRequest(BaseModel):
    goal: str | None = Field(default=None, min_length=3, max_length=1000)
    summary: str | None = Field(default=None, max_length=2000)
    constraints: list[str] | None = None
    priority: Priority | None = None
    deadline: str | None = None
    tasks: list[TaskEditInput] | None = None
    regenerate: bool = False


class ApprovalDecisionRequest(BaseModel):
    reviewer: str = Field(default="Human Reviewer", min_length=1, max_length=100)
    comment: str = Field(default="", max_length=1000)


class RejectionDecisionRequest(BaseModel):
    reviewer: str = Field(default="Human Reviewer", min_length=1, max_length=100)
    reason: str = Field(min_length=3, max_length=1000)


class ApprovalRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    plan_id: str
    decision: str
    reviewer: str
    comment: str | None = None
    decided_at: datetime


class ExecutionPlanOut(BaseModel):
    plan_id: str
    request_id: str
    original_instruction: str
    goal: str
    domain: str
    summary: str
    status: str
    priority: Priority
    deadline: str | None = None
    constraints: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    tasks: list[TaskNode]
    execution_order: list[str] = Field(default_factory=list)
    parallel_groups: list[list[str]] = Field(default_factory=list)
    blocked_tasks: list[str] = Field(default_factory=list)
    dag_valid: bool = True
    validation_errors: list[str] = Field(default_factory=list)
    approval_required: bool = True
    planner_mode: str = "deterministic_fallback"
    llm_provider: str = "fallback"
    created_at: datetime
    updated_at: datetime
    approval_records: list[ApprovalRecordOut] = Field(default_factory=list)


class PlanSummaryOut(BaseModel):
    plan_id: str
    goal: str
    domain: str
    status: str
    priority: Priority
    task_count: int
    dag_valid: bool
    planner_mode: str
    created_at: datetime
    updated_at: datetime


class HealthOut(BaseModel):
    status: str
    module: str
    database: str
    agent_count: int
    total_plans: int
    pending_approvals: int
    llm_provider_configured: str
    llm_model: str
    llm_available: bool
    taskbench_processed_available: bool
