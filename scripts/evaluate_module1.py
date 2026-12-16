"""Run Module 1 evaluation against the curated OpenCrewBot evaluation dataset.

Usage (from project root):
    .\backend\.venv\Scripts\python.exe scripts\evaluate_module1.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.core.planning_engine import PlanningEngine  # noqa: E402
from app.schemas.planning import PlanCreateRequest  # noqa: E402


def main() -> int:
    eval_path = PROJECT_ROOT / "data" / "evaluation" / "opencrewbot_eval_dataset.json"
    data = json.loads(eval_path.read_text(encoding="utf-8"))
    scenarios = data["scenarios"]

    engine = PlanningEngine()
    metrics = {
        "total": len(scenarios),
        "json_valid": 0,
        "dag_valid": 0,
        "agent_selection_match": 0,
        "parallel_match": 0,
    }
    parallel_cases = 0

    for case in scenarios:
        parsed, plan = engine.create_plan(PlanCreateRequest(instruction=case["instruction"], use_llm=False))
        # Valid Pydantic serialization confirms JSON validity
        _ = plan.model_dump_json()
        metrics["json_valid"] += 1

        if plan.dag_valid == case.get("expect_dag_valid", True):
            metrics["dag_valid"] += 1

        assigned = {t.assigned_agent for t in plan.tasks if t.assigned_agent}
        expected_agents = set(case.get("expected_agents", []))
        unassigned_ok = (not case.get("expect_unassigned_task")) or any(
            t.assigned_agent is None and t.human_intervention_required for t in plan.tasks
        )
        if expected_agents.issubset(assigned) and unassigned_ok:
            metrics["agent_selection_match"] += 1

        if "expect_parallel" in case:
            parallel_cases += 1
            has_parallel = any(len(g) > 1 for g in plan.parallel_groups)
            if has_parallel == case["expect_parallel"]:
                metrics["parallel_match"] += 1

    print("=== OpenCrewBot 2.0 Module 1 Evaluation Report ===")
    print(f"Dataset: {data['dataset_name']} ({metrics['total']} scenarios)")
    print(f"JSON / Schema Validity: {metrics['json_valid']}/{metrics['total']}")
    print(f"DAG Validity Accuracy:  {metrics['dag_valid']}/{metrics['total']}")
    print(f"Agent Selection Match:  {metrics['agent_selection_match']}/{metrics['total']}")
    print(f"Parallel/Seq Match:     {metrics['parallel_match']}/{parallel_cases}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
