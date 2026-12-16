import json
import time
import uuid
from typing import Any
from sqlalchemy.orm import Session

from app.execution.models.execution_models import TaskArtifact, ToolCall
from app.evidence.evidence_service import evidence_service
from app.execution.tools.base_tool import BaseTool, ToolExecutionOutput, ToolMetadata
from app.execution.tools.calculator_tool import CalculatorTool
from app.execution.tools.file_tools import (
    DataAnalysisTool,
    DocumentGeneratorTool,
    FileReaderTool,
    FileWriterTool,
)
from app.execution.tools.web_search_tool import WebSearchTool

SENSITIVE_KEYS = {"api_key", "token", "password", "secret", "authorization"}


def sanitize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for k, v in payload.items():
        if any(s in k.lower() for s in SENSITIVE_KEYS):
            cleaned[k] = "***REDACTED***"
        elif isinstance(v, str) and len(v) > 500:
            cleaned[k] = v[:500] + "...[truncated]"
        else:
            cleaned[k] = v
    return cleaned


class ToolRegistry:
    """Centralized registry for all controlled Module 2 tools."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}
        for tool in (
            WebSearchTool(),
            CalculatorTool(),
            DataAnalysisTool(),
            FileReaderTool(),
            FileWriterTool(),
            DocumentGeneratorTool(),
        ):
            self._tools[tool.metadata.tool_id] = tool

    def list_tools(self) -> list[ToolMetadata]:
        return [t.metadata for t in self._tools.values()]

    def get_tool(self, tool_id: str) -> BaseTool | None:
        return self._tools.get(tool_id)


class ToolExecutor:
    """Permission-checked, audited tool execution wrapper."""

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self.registry = registry or default_tool_registry

    def invoke(
        self,
        db: Session,
        execution_id: str,
        task_execution_id: str,
        agent_id: str,
        allowed_tools: tuple[str, ...],
        tool_id: str,
        params: dict[str, Any],
    ) -> ToolExecutionOutput:
        tool = self.registry.get_tool(tool_id)
        sanitized = sanitize_payload(params)
        call_id = f"tcall_{uuid.uuid4().hex[:10]}"
        start = time.perf_counter()

        if not tool:
            out = ToolExecutionOutput(status="error", error=f"Unknown tool '{tool_id}'.")
        elif tool_id not in allowed_tools:
            out = ToolExecutionOutput(
                status="error",
                error=f"Permission denied: agent '{agent_id}' is not authorized to use tool '{tool_id}'.",
            )
        else:
            out = tool.run(params, execution_id=execution_id, task_execution_id=task_execution_id, agent_id=agent_id)

        duration_ms = int((time.perf_counter() - start) * 1000)

        db.add(
            ToolCall(
                tool_call_id=call_id,
                execution_id=execution_id,
                task_execution_id=task_execution_id,
                agent_id=agent_id,
                tool_name=tool_id,
                sanitized_input_json=json.dumps(sanitized),
                output_summary=out.summary or out.error,
                status=out.status,
                duration_ms=duration_ms,
                error_details=out.error,
            )
        )
        evidence_service.record(
            db,
            module_id="module_2",
            component_id="tool_executor",
            operation_type="tool_invocation",
            event_type="tool.completed" if out.status == "success" else "tool.failed",
            actual_outcome=out.status,
            validation_status="passed" if out.status == "success" else "failed",
            execution_id=execution_id,
            task_id=task_execution_id,
            agent_id=agent_id,
            error_category="tool_error" if out.status != "success" else None,
            duration_ms=int((time.perf_counter() - start) * 1000),
            input_reference=f"tool-call:{call_id}",
            output_reference=out.data.get("artifact_id") if isinstance(out.data, dict) else None,
            metadata={"tool_id": tool_id, "status": out.status, "input_keys": sorted(sanitized.keys())},
            dedupe_key=f"tool-call:{call_id}",
        )

        # Register artifact if tool wrote one
        if out.status == "success" and "artifact_id" in out.data:
            db.add(
                TaskArtifact(
                    artifact_id=out.data["artifact_id"],
                    execution_id=execution_id,
                    task_execution_id=task_execution_id,
                    agent_id=agent_id,
                    file_name=out.data["file_name"],
                    file_type=out.data["file_type"],
                    storage_path=out.data["storage_path"],
                    size_bytes=out.data["size_bytes"],
                    checksum_sha256=out.data["checksum_sha256"],
                    source_references_json=json.dumps([]),
                )
            )
        db.flush()
        return out


default_tool_registry = ToolRegistry()
tool_executor = ToolExecutor(default_tool_registry)
