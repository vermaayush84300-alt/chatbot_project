import pytest
from app.execution.tools.calculator_tool import safe_eval_math
from app.execution.tools.tool_registry import ToolExecutor, default_tool_registry, sanitize_payload


def test_calculator_safe_eval():
    assert safe_eval_math("120000 / (500 - 150)") == pytest.approx(342.85714, rel=1e-4)
    with pytest.raises(ValueError):
        safe_eval_math("__import__('os').system('echo hacked')")


def test_tool_permission_enforcement(test_db_session):
    db, _ = test_db_session
    executor = ToolExecutor(default_tool_registry)
    # Market researcher is NOT allowed to use calculator
    res = executor.invoke(
        db=db,
        execution_id="exec_perm_test",
        task_execution_id="etask_1",
        agent_id="market_researcher",
        allowed_tools=("web_search", "file_reader"),
        tool_id="calculator",
        params={"expression": "1 + 1"},
    )
    assert res.status == "error"
    assert "permission denied" in (res.error or "").lower()


def test_sanitize_payload_redacts_secrets():
    cleaned = sanitize_payload({"api_key": "sk-secret", "query": "test"})
    assert cleaned["api_key"] == "***REDACTED***"
    assert cleaned["query"] == "test"
