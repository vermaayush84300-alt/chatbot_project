import hashlib
from pathlib import Path
from typing import Any
import uuid

import pandas as pd

from app.config import PROJECT_ROOT
from app.execution.tools.base_tool import BaseTool, ToolExecutionOutput, ToolMetadata

ALLOWED_READ_ROOT = (PROJECT_ROOT / "data").resolve()
ARTIFACTS_ROOT = (PROJECT_ROOT / "data" / "artifacts").resolve()
MAX_READ_BYTES = 262_144  # 256 KB
MAX_WRITE_BYTES = 1_048_576  # 1 MB


def _safe_resolve(base: Path, rel_path: str) -> Path:
    target = (base / rel_path).resolve()
    if base not in target.parents and target != base:
        raise PermissionError("Path traversal outside authorized directory is forbidden.")
    return target


class DataAnalysisTool(BaseTool):
    metadata = ToolMetadata(
        tool_id="data_analysis",
        tool_name="Data Analysis Tool",
        description="Inspects authorized CSV/JSONL/Parquet datasets under data/ and computes summary statistics.",
        required_permissions=("read_datasets",),
        timeout_seconds=20,
        side_effect="read_only",
    )

    def run(self, params: dict[str, Any], execution_id: str, task_execution_id: str, agent_id: str) -> ToolExecutionOutput:
        rel_path = str(params.get("dataset_path", "evaluation/opencrewbot_eval_dataset.json")).strip()
        try:
            target = _safe_resolve(ALLOWED_READ_ROOT, rel_path)
            if not target.exists():
                return ToolExecutionOutput(status="error", error=f"Dataset not found: {rel_path}")
            if target.suffix == ".csv":
                df = pd.read_csv(target)
            elif target.suffix == ".parquet":
                df = pd.read_parquet(target).head(500)
            elif target.suffix == ".jsonl":
                df = pd.read_json(target, lines=True).head(500)
            else:
                return ToolExecutionOutput(
                    status="success",
                    data={"path": rel_path, "size_bytes": target.stat().st_size, "note": "Non-tabular file inspected."},
                    summary=f"Inspected file '{rel_path}' ({target.stat().st_size} bytes).",
                )
            return ToolExecutionOutput(
                status="success",
                data={
                    "path": rel_path,
                    "rows_sampled": len(df),
                    "columns": list(df.columns),
                    "missing_values": {str(k): int(v) for k, v in df.isna().sum().to_dict().items()},
                },
                summary=f"Analyzed '{rel_path}': {len(df)} rows, {len(df.columns)} columns.",
            )
        except Exception as exc:
            return ToolExecutionOutput(status="error", error=str(exc))


class FileReaderTool(BaseTool):
    metadata = ToolMetadata(
        tool_id="file_reader",
        tool_name="File Reader Tool",
        description="Reads authorized files inside data/ with size and path-traversal limits.",
        required_permissions=("read_datasets",),
        timeout_seconds=10,
        side_effect="read_only",
    )

    def run(self, params: dict[str, Any], execution_id: str, task_execution_id: str, agent_id: str) -> ToolExecutionOutput:
        rel_path = str(params.get("path", "")).strip()
        if not rel_path:
            return ToolExecutionOutput(status="error", error="Missing 'path' parameter.")
        try:
            target = _safe_resolve(ALLOWED_READ_ROOT, rel_path)
            if not target.exists() or not target.is_file():
                return ToolExecutionOutput(status="error", error=f"File not found: {rel_path}")
            raw = target.read_bytes()[:MAX_READ_BYTES]
            text = raw.decode("utf-8", errors="replace")
            return ToolExecutionOutput(
                status="success",
                data={"path": rel_path, "size_bytes": len(raw), "preview": text[:2000]},
                summary=f"Read {len(raw)} bytes from '{rel_path}'.",
            )
        except Exception as exc:
            return ToolExecutionOutput(status="error", error=str(exc))


class FileWriterTool(BaseTool):
    metadata = ToolMetadata(
        tool_id="file_writer",
        tool_name="File Writer Tool",
        description="Writes authorized execution artifacts inside data/artifacts/{execution_id}/.",
        required_permissions=("draft_deliverable",),
        timeout_seconds=10,
        side_effect="artifact_write",
    )

    def run(self, params: dict[str, Any], execution_id: str, task_execution_id: str, agent_id: str) -> ToolExecutionOutput:
        file_name = Path(str(params.get("file_name", "output.md"))).name
        content = str(params.get("content", ""))
        encoded = content.encode("utf-8")
        if len(encoded) > MAX_WRITE_BYTES:
            return ToolExecutionOutput(status="error", error="Artifact exceeds 1 MB size limit.")
        exec_dir = (ARTIFACTS_ROOT / execution_id).resolve()
        exec_dir.mkdir(parents=True, exist_ok=True)
        target = _safe_resolve(exec_dir, file_name)
        target.write_bytes(encoded)
        checksum = hashlib.sha256(encoded).hexdigest()
        artifact_id = f"art_{uuid.uuid4().hex[:10]}"
        return ToolExecutionOutput(
            status="success",
            data={
                "artifact_id": artifact_id,
                "file_name": file_name,
                "file_type": target.suffix.lstrip(".") or "txt",
                "storage_path": str(target),
                "size_bytes": len(encoded),
                "checksum_sha256": checksum,
            },
            summary=f"Saved artifact '{file_name}' ({len(encoded)} bytes).",
        )


class DocumentGeneratorTool(BaseTool):
    metadata = ToolMetadata(
        tool_id="document_generator",
        tool_name="Document Generator Tool",
        description="Generates structured Markdown deliverables and stores them as execution artifacts.",
        required_permissions=("draft_deliverable",),
        timeout_seconds=10,
        side_effect="artifact_write",
    )

    def run(self, params: dict[str, Any], execution_id: str, task_execution_id: str, agent_id: str) -> ToolExecutionOutput:
        title = str(params.get("title", "Execution Deliverable")).strip()
        sections: dict[str, Any] = params.get("sections", {})
        lines = [f"# {title}", ""]
        for heading, body in sections.items():
            lines.append(f"## {heading}")
            if isinstance(body, list):
                lines.extend(f"- {item}" for item in body)
            elif isinstance(body, dict):
                lines.extend(f"- **{k}:** {v}" for k, v in body.items())
            else:
                lines.append(str(body))
            lines.append("")
        markdown = "\n".join(lines)
        writer = FileWriterTool()
        return writer.run(
            {"file_name": params.get("file_name", "report.md"), "content": markdown},
            execution_id=execution_id,
            task_execution_id=task_execution_id,
            agent_id=agent_id,
        )
