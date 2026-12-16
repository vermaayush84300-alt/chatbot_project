import ast
import operator
from typing import Any

from app.execution.tools.base_tool import BaseTool, ToolExecutionOutput, ToolMetadata

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def safe_eval_math(expr: str) -> float:
    """Safely evaluate arithmetic expressions using AST without eval()."""
    node = ast.parse(expr, mode="eval").body

    def _eval(n: ast.AST) -> float:
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN_OPS:
            return float(_BIN_OPS[type(n.op)](_eval(n.left), _eval(n.right)))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UNARY_OPS:
            return float(_UNARY_OPS[type(n.op)](_eval(n.operand)))
        raise ValueError(f"Unsupported expression element: {type(n).__name__}")

    return _eval(node)


class CalculatorTool(BaseTool):
    metadata = ToolMetadata(
        tool_id="calculator",
        tool_name="Calculator Tool",
        description="Performs safe deterministic arithmetic and financial formula calculations.",
        required_permissions=("financial_planning",),
        timeout_seconds=5,
        side_effect="read_only",
    )

    def run(self, params: dict[str, Any], execution_id: str, task_execution_id: str, agent_id: str) -> ToolExecutionOutput:
        expr = str(params.get("expression", "")).strip()
        if not expr:
            return ToolExecutionOutput(status="error", error="Missing 'expression' parameter.")
        try:
            value = safe_eval_math(expr)
            return ToolExecutionOutput(
                status="success",
                data={"expression": expr, "result": round(value, 4)},
                summary=f"Computed {expr} = {round(value, 4)}",
            )
        except Exception as exc:
            return ToolExecutionOutput(status="error", error=f"Calculation failed: {exc}")
