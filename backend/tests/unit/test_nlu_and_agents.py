from app.agents.registry import AgentRegistry
from app.core.agent_selector import AgentSelector
from app.core.goal_extractor import GoalExtractor
from app.core.instruction_parser import InstructionParser
from app.schemas.planning import AgentAvailability, AgentUpdateRequest, Priority, TaskNode


def test_simple_instruction_parsing_and_goal_extraction():
    parser = InstructionParser()
    extractor = GoalExtractor()
    parsed = parser.parse("Benchmark 5 edtech competitors.", use_llm=False)
    goal = extractor.extract(parsed)

    assert parsed.complexity == "simple"
    assert parsed.number_of_competitors == 5
    assert "competitor_analysis" in parsed.required_capabilities
    assert goal.main_goal == "Benchmark 5 edtech competitors"
    assert goal.key_entities["competitor_count"] == 5


def test_complex_instruction_parsing_with_deadline_and_priority():
    parser = InstructionParser()
    parsed = parser.parse(
        "Urgently research the overseas education market, identify five competitors, "
        "analyze their marketing strategies, and prepare a detailed report by Friday.",
        use_llm=False,
    )
    assert parsed.domain == "overseas_education"
    assert parsed.number_of_competitors == 5
    assert parsed.priority == Priority.urgent
    assert parsed.deadline == "Friday"
    assert parsed.complexity == "complex"
    assert {"market_research", "competitor_analysis", "marketing_strategy", "report_writing"}.issubset(
        set(parsed.required_capabilities)
    )


def test_agent_selection_matches_capabilities():
    reg = AgentRegistry()
    selector = AgentSelector(reg)
    task = TaskNode(
        task_id="T1",
        description="Analyze sales conversion funnel",
        task_type="sales_analysis",
        required_capabilities=["data_analysis", "sales_analysis"],
    )
    res = selector.select_for_task(task)
    assert res.selected_agent_id == "data_analyst"
    assert res.human_intervention_required is False
    assert res.missing_capabilities == []


def test_missing_agent_capability_leaves_task_unassigned():
    reg = AgentRegistry()
    selector = AgentSelector(reg)
    task = TaskNode(
        task_id="T1",
        description="Perform statutory patent filing",
        task_type="legal_audit",
        required_capabilities=["patent_filing", "legal_compliance_audit"],
    )
    res = selector.select_for_task(task)
    assert res.selected_agent_id is None
    assert res.human_intervention_required is True
    assert "patent_filing" in res.missing_capabilities
    assert "unassigned" in res.explanation.lower() or "no registered agent" in res.explanation.lower()


def test_unavailable_agent_is_not_selected():
    reg = AgentRegistry()
    reg.update_agent("competitor_analyst", AgentUpdateRequest(availability=AgentAvailability.inactive))
    selector = AgentSelector(reg)
    task = TaskNode(
        task_id="T1",
        description="Benchmark 5 competitors",
        task_type="competitor_analysis",
        required_capabilities=["competitor_analysis", "benchmarking"],
    )
    res = selector.select_for_task(task)
    assert res.selected_agent_id is None
    assert res.human_intervention_required is True
    assert "inactive" in res.explanation.lower()
