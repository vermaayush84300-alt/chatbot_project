from app.core.dependency_manager import DependencyManager
from app.core.plan_validator import PlanValidator
from app.schemas.planning import TaskNode


def test_sequential_and_parallel_task_identification():
    dm = DependencyManager()
    tasks = [
        {"task_id": "T1", "depends_on": [], "assigned_agent": "market_researcher"},
        {"task_id": "T2", "depends_on": [], "assigned_agent": "developer_agent"},
        {"task_id": "T3", "depends_on": ["T1", "T2"], "assigned_agent": "report_writer"},
    ]
    res = dm.analyze(tasks)
    assert res.valid is True
    assert res.parallel_groups == [["T1", "T2"], ["T3"]]
    assert res.execution_order.index("T1") < res.execution_order.index("T3")
    assert res.execution_order.index("T2") < res.execution_order.index("T3")
    assert "T3" in res.blocked_tasks


def test_circular_dependency_detection():
    dm = DependencyManager()
    tasks = [
        {"task_id": "T1", "depends_on": ["T3"]},
        {"task_id": "T2", "depends_on": ["T1"]},
        {"task_id": "T3", "depends_on": ["T2"]},
    ]
    res = dm.analyze(tasks)
    assert res.valid is False
    assert res.execution_order == []
    assert any("circular dependency" in e.lower() for e in res.errors)


def test_invalid_task_ids_and_duplicates_rejected():
    dm = DependencyManager()
    tasks = [
        {"task_id": "T1", "depends_on": ["T99"]},
        {"task_id": "T1", "depends_on": []},
    ]
    res = dm.analyze(tasks)
    assert res.valid is False
    assert any("duplicate task ids" in e.lower() for e in res.errors)
    assert any("unknown task id" in e.lower() for e in res.errors)


def test_plan_validator_rejects_unknown_agent():
    validator = PlanValidator()
    tasks = [
        TaskNode(
            task_id="T1",
            description="Run task",
            assigned_agent="non_existent_agent",
            required_capabilities=["planning"],
        )
    ]
    report = validator.validate(tasks)
    assert report.valid is False
    assert any("unknown agent" in e.lower() for e in report.errors)
