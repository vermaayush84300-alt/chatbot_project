from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
import uuid

from app.services.llm_service import LLMService, llm_service


class AgentLifecycleState(str, Enum):
    INITIALIZED = "INITIALIZED"
    CONTEXT_LOADED = "CONTEXT_LOADED"
    READY = "READY"
    EXECUTING = "EXECUTING"
    RESULT_GENERATED = "RESULT_GENERATED"
    VALIDATING = "VALIDATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass
class AgentContext:
    execution_id: str
    task_execution_id: str
    plan_task_id: str
    original_objective: str
    task_description: str
    task_objective: str
    expected_output: str
    upstream_outputs: dict[str, Any] = field(default_factory=dict)
    artifact_references: list[str] = field(default_factory=list)
    tool_executor: Any = None
    use_llm: bool = True


@dataclass
class AgentExecutionResult:
    result_id: str
    execution_id: str
    task_id: str
    agent_id: str
    status: str  # "completed" | "failed"
    structured_output: dict[str, Any]
    summary: str
    artifact_references: list[str] = field(default_factory=list)
    evidence_sources: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    mode: str = "deterministic_test_agent"
    completed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class BaseAgent(ABC):
    """Abstract base class for all Module 2 specialist agents."""

    agent_id: str = "base_agent"
    agent_name: str = "Base Agent"
    description: str = ""
    capabilities: tuple[str, ...] = ()
    supported_task_types: tuple[str, ...] = ()
    allowed_tools: tuple[str, ...] = ()

    def __init__(self, llm: LLMService | None = None) -> None:
        self.llm = llm or llm_service
        self.lifecycle_state = AgentLifecycleState.INITIALIZED

    def run(self, context: AgentContext) -> AgentExecutionResult:
        self.lifecycle_state = AgentLifecycleState.CONTEXT_LOADED
        self.lifecycle_state = AgentLifecycleState.READY
        self.lifecycle_state = AgentLifecycleState.EXECUTING
        try:
            result = self.execute(context)
            self.lifecycle_state = AgentLifecycleState.RESULT_GENERATED
            self.lifecycle_state = AgentLifecycleState.VALIDATING
            if not result.structured_output or not result.summary.strip():
                raise ValueError(f"Agent '{self.agent_id}' produced an empty result.")
            self.lifecycle_state = AgentLifecycleState.COMPLETED
            return result
        except Exception as exc:
            self.lifecycle_state = AgentLifecycleState.FAILED
            return AgentExecutionResult(
                result_id=f"res_{uuid.uuid4().hex[:10]}",
                execution_id=context.execution_id,
                task_id=context.plan_task_id,
                agent_id=self.agent_id,
                status="failed",
                structured_output={},
                summary=f"Agent execution failed: {exc}",
                errors=[str(exc)],
            )

    @abstractmethod
    def execute(self, context: AgentContext) -> AgentExecutionResult:
        """Execute the assigned task using only the injected context and authorized tools."""
