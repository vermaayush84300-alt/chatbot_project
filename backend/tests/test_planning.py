from app.core.planning_engine import PlanningEngine
from app.schemas.planning import PlanCreateRequest


def test_overseas_education_complex_plan_generation():
    engine = PlanningEngine()
    req = PlanCreateRequest(
        instruction=(
            "Research the overseas education market, identify five competitors, "
            "analyze their marketing strategies, and prepare a detailed report."
        ),
        use_llm=False,
    )
    parsed, plan = engine.create_plan(req)

    assert parsed.number_of_competitors == 5
    assert plan.status == "plan_created"
    assert plan.dag_valid is True
    assert len(plan.tasks) == 4
    agents = [t.assigned_agent for t in plan.tasks]
    assert agents == [
        "market_researcher",
        "competitor_analyst",
        "marketing_strategist",
        "report_writer",
    ]
    assert plan.execution_order == ["T1", "T2", "T3", "T4"]


def test_parallel_task_decomposition_plan():
    engine = PlanningEngine()
    req = PlanCreateRequest(
        instruction=(
            "Research the Indian EV market, analyze our sales funnel spreadsheet, "
            "and inspect our GitHub repository before preparing a final report."
        ),
        use_llm=False,
    )
    _, plan = engine.create_plan(req)

    assert plan.dag_valid is True
    assert len(plan.parallel_groups[0]) >= 2
    assert plan.tasks[-1].assigned_agent == "report_writer"
    assert len(plan.tasks[-1].depends_on) >= 2
