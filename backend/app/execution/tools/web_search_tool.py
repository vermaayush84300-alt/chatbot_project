from datetime import datetime, timezone
from typing import Any

from app.execution.tools.base_tool import BaseTool, ToolExecutionOutput, ToolMetadata


class WebSearchTool(BaseTool):
    metadata = ToolMetadata(
        tool_id="web_search",
        tool_name="Web Search Tool",
        description="Queries configured public search provider; never fabricates live search results.",
        required_permissions=("read_public_sources",),
        timeout_seconds=15,
        side_effect="external_read",
    )

    def run(self, params: dict[str, Any], execution_id: str, task_execution_id: str, agent_id: str) -> ToolExecutionOutput:
        query = str(params.get("query", "")).strip()
        if not query:
            return ToolExecutionOutput(status="error", error="Missing 'query' parameter.")
        # No live search API key is configured in local standalone mode; never fabricate URLs.
        return ToolExecutionOutput(
            status="success",
            data={
                "query": query,
                "mode": "unconfigured_no_live_search",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "results": [],
                "note": "No live web search provider configured; results intentionally empty (no fabricated URLs).",
            },
            summary=f"Web search checked for '{query}' (no live search provider configured).",
        )
