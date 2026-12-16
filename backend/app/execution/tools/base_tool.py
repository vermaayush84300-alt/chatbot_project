from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolMetadata:
    tool_id: str
    tool_name: str
    description: str
    required_permissions: tuple[str, ...] = ()
    timeout_seconds: int = 15
    side_effect: str = "read_only"  # read_only | artifact_write | external_read
    requires_human_approval: bool = False
    available: bool = True


@dataclass
class ToolExecutionOutput:
    status: str  # "success" | "error"
    data: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    error: str | None = None


class BaseTool(ABC):
    metadata: ToolMetadata

    @abstractmethod
    def run(self, params: dict[str, Any], execution_id: str, task_execution_id: str, agent_id: str) -> ToolExecutionOutput:
        """Execute the tool with validated parameters."""
