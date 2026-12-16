import json
from pathlib import Path
from app.core.planning_engine import PlanningEngine
from app.schemas.planning import PlanCreateRequest

EVAL_PATH = Path(__file__).resolve().parents[2] / "data" / "evaluation" / "opencrewbot_eval_dataset.json"


def test_evaluation_dataset_scenarios():
    payload = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
    scenarios = payload["scenarios"]
    assert len(scenarios) >= 25

    engine = PlanningEngine()
    for case in scenarios:
        req = PlanCreateRequest(instruction=case["instruction"], use_llm=False)
        parsed, plan = engine.create_plan(req)

        assert plan.dag_valid is case["expect_dag_valid"], f"{case['id']} failed DAG validity"
        assert len(plan.tasks) >= 1, f"{case['id']} produced zero tasks"

        if "expected_domain" in case:
            assert plan.domain == case["expected_domain"], f"{case['id']} domain mismatch: {plan.domain}"
        if "expected_competitor_count" in case:
            assert parsed.number_of_competitors == case["expected_competitor_count"], f"{case['id']} competitor count"
        if "expected_priority" in case:
            assert plan.priority.value == case["expected_priority"], f"{case['id']} priority mismatch"
        if "expected_deadline" in case:
            assert plan.deadline == case["expected_deadline"], f"{case['id']} deadline mismatch"
        if case.get("expect_parallel"):
            assert any(len(g) > 1 for g in plan.parallel_groups), f"{case['id']} expected parallel group"
        if case.get("expect_unassigned_task"):
            assert any(t.assigned_agent is None and t.human_intervention_required for t in plan.tasks), (
                f"{case['id']} expected unassigned task"
            )
        for expected_agent in case.get("expected_agents", []):
            assigned = {t.assigned_agent for t in plan.tasks if t.assigned_agent}
            assert expected_agent in assigned, f"{case['id']} missing expected agent {expected_agent}"
