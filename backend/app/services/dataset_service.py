import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import networkx as nx
import pandas as pd

from app.config import PROJECT_ROOT

logger = logging.getLogger(__name__)


class DatasetProcessingError(RuntimeError):
    """Raised when TaskBench raw data cannot be loaded or validated."""


class DatasetService:
    """Ingests, validates, cleans, and normalizes Microsoft TaskBench & OpenCrewBot evaluation datasets."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or (PROJECT_ROOT / "data")
        self.raw_dir = self.data_dir / "raw" / "taskbench"
        self.processed_dir = self.data_dir / "processed"
        self.evaluation_dir = self.data_dir / "evaluation"

    @staticmethod
    def _safe_json_loads(value: Any, default: Any) -> tuple[Any, bool]:
        if isinstance(value, (list, dict)):
            return value, True
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return default, False
        if not isinstance(value, str):
            return default, False
        text = value.strip()
        if not text:
            return default, False
        try:
            return json.loads(text), True
        except json.JSONDecodeError:
            return default, False

    @staticmethod
    def _validate_tool_dag(nodes: list[Any], links: list[Any]) -> tuple[bool, bool]:
        """Return (dag_valid, has_parallel_branches) for TaskBench tool links."""
        if not isinstance(nodes, list) or not nodes:
            return False, False
        if not isinstance(links, list):
            return False, False

        graph = nx.DiGraph()
        node_names: list[str] = []
        for idx, node in enumerate(nodes):
            if isinstance(node, dict) and node.get("task"):
                name = f"{idx}:{node['task']}"
            else:
                name = f"{idx}:unknown"
            node_names.append(name)
            graph.add_node(name)

        # Links in TaskBench typically use {"source": "toolA", "target": "toolB"} or indices
        task_to_nodes: dict[str, list[str]] = {}
        for idx, node in enumerate(nodes):
            if isinstance(node, dict) and node.get("task"):
                task_to_nodes.setdefault(str(node["task"]), []).append(node_names[idx])

        for link in links:
            if not isinstance(link, dict):
                continue
            src = link.get("source")
            tgt = link.get("target")
            if isinstance(src, int) and isinstance(tgt, int) and 0 <= src < len(node_names) and 0 <= tgt < len(node_names):
                if src != tgt:
                    graph.add_edge(node_names[src], node_names[tgt])
            elif isinstance(src, str) and isinstance(tgt, str):
                src_nodes = task_to_nodes.get(src, [])
                tgt_nodes = task_to_nodes.get(tgt, [])
                if src_nodes and tgt_nodes and src_nodes[0] != tgt_nodes[0]:
                    graph.add_edge(src_nodes[0], tgt_nodes[0])

        is_dag = nx.is_directed_acyclic_graph(graph)
        has_parallel = False
        if is_dag and len(graph.nodes) > 1:
            generations = list(nx.topological_generations(graph))
            has_parallel = any(len(gen) > 1 for gen in generations)
        return is_dag, has_parallel

    def process_taskbench_raw(self, raw_files: list[Path] | None = None) -> dict[str, Any]:
        """Load raw TaskBench JSONL/Parquet files, clean/deduplicate, validate, and save processed outputs."""
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        files = raw_files or sorted(self.raw_dir.glob("*_raw.parquet"))
        if not files:
            raise DatasetProcessingError(f"No raw TaskBench parquet files found in {self.raw_dir}")

        frames: list[pd.DataFrame] = []
        per_config_raw_counts: dict[str, int] = {}

        for file_path in files:
            config_name = file_path.stem.replace("_raw", "")
            df = pd.read_parquet(file_path)
            per_config_raw_counts[config_name] = len(df)
            df["config"] = config_name
            df["split"] = "test"
            frames.append(df)

        combined = pd.concat(frames, ignore_index=True)
        total_raw = len(combined)

        # Normalize & validate columns safely across schema differences
        required_cols = ["id", "instruction", "tool_nodes", "tool_links", "tool_steps"]
        for col in required_cols:
            if col not in combined.columns:
                combined[col] = None

        # Drop rows with missing/blank id or instruction
        combined["id"] = combined["id"].astype(str).str.strip()
        combined["instruction"] = combined["instruction"].fillna("").astype(str).str.strip()
        missing_mask = (combined["id"] == "") | (combined["id"] == "nan") | (combined["instruction"] == "")
        dropped_missing = int(missing_mask.sum())
        combined = combined[~missing_mask].copy()

        # Deduplicate by (config, id)
        before_dedup = len(combined)
        combined = combined.drop_duplicates(subset=["config", "id"], keep="first").copy()
        dropped_duplicates = before_dedup - len(combined)

        normalized_rows: list[dict[str, Any]] = []
        invalid_records = 0

        for row in combined.to_dict(orient="records"):
            nodes, nodes_ok = self._safe_json_loads(row.get("tool_nodes"), [])
            links, links_ok = self._safe_json_loads(row.get("tool_links"), [])
            steps, steps_ok = self._safe_json_loads(row.get("tool_steps"), [])

            if not nodes_ok or not isinstance(nodes, list) or len(nodes) == 0:
                invalid_records += 1
                continue
            if not links_ok:
                links = []
            if not steps_ok:
                steps = []

            dag_valid, has_parallel = self._validate_tool_dag(nodes, links)
            tool_names = [str(n.get("task", "")).strip() for n in nodes if isinstance(n, dict) and n.get("task")]
            raw_type = str(row.get("type") or "").strip().lower()
            if raw_type not in {"single", "chain", "dag"}:
                if len(tool_names) <= 1:
                    raw_type = "single"
                elif has_parallel:
                    raw_type = "dag"
                else:
                    raw_type = "chain"

            normalized_rows.append(
                {
                    "record_id": f"{row['config']}_{row['id']}",
                    "source_id": str(row["id"]),
                    "config": str(row["config"]),
                    "split": str(row.get("split", "test")),
                    "graph_type": raw_type,
                    "n_tools": int(row.get("n_tools") or len(tool_names)),
                    "instruction": str(row["instruction"]),
                    "tool_names_json": json.dumps(tool_names),
                    "tool_steps_json": json.dumps(steps),
                    "tool_nodes_json": json.dumps(nodes),
                    "tool_links_json": json.dumps(links),
                    "dag_valid": bool(dag_valid),
                    "has_parallel_branches": bool(has_parallel),
                }
            )

        processed_df = pd.DataFrame(normalized_rows)
        out_parquet = self.processed_dir / "taskbench_normalized.parquet"
        out_sample = self.processed_dir / "taskbench_sample.jsonl"
        out_summary = self.processed_dir / "taskbench_summary.json"

        processed_df.to_parquet(out_parquet, index=False)

        # Save a stratified sample (up to 300 records across configs & graph types) for fast inspection/testing
        sample_parts: list[pd.DataFrame] = []
        if not processed_df.empty:
            for _, group in processed_df.groupby(["config", "graph_type"]):
                sample_parts.append(group.head(35))
        sample_df = pd.concat(sample_parts, ignore_index=True) if sample_parts else processed_df
        sample_df.to_json(out_sample, orient="records", lines=True, force_ascii=False)

        summary = {
            "dataset": "microsoft/Taskbench",
            "processed_at": datetime.now(timezone.utc).isoformat(),
            "raw_counts_by_config": per_config_raw_counts,
            "total_raw_records": total_raw,
            "dropped_missing_values": dropped_missing,
            "dropped_duplicates": dropped_duplicates,
            "dropped_invalid_json_or_empty_nodes": invalid_records,
            "total_valid_normalized_records": len(processed_df),
            "counts_by_config": processed_df["config"].value_counts().to_dict() if not processed_df.empty else {},
            "counts_by_graph_type": processed_df["graph_type"].value_counts().to_dict() if not processed_df.empty else {},
            "dag_valid_count": int(processed_df["dag_valid"].sum()) if not processed_df.empty else 0,
            "parallel_branch_count": int(processed_df["has_parallel_branches"].sum()) if not processed_df.empty else 0,
            "output_files": {
                "normalized_parquet": str(out_parquet),
                "sample_jsonl": str(out_sample),
            },
        }
        out_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary

    def load_processed_summary(self) -> dict[str, Any] | None:
        summary_path = self.processed_dir / "taskbench_summary.json"
        if not summary_path.exists():
            return None
        return json.loads(summary_path.read_text(encoding="utf-8"))

    def load_processed_sample(self, limit: int = 20) -> list[dict[str, Any]]:
        sample_path = self.processed_dir / "taskbench_sample.jsonl"
        if not sample_path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with sample_path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rows.append(json.loads(line))
                    if len(rows) >= limit:
                        break
        return rows

    def load_evaluation_dataset(self) -> dict[str, Any] | None:
        eval_path = self.evaluation_dir / "opencrewbot_eval_dataset.json"
        if not eval_path.exists():
            return None
        return json.loads(eval_path.read_text(encoding="utf-8"))


dataset_service = DatasetService()
