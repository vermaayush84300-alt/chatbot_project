from dataclasses import dataclass
from app.execution.agents.base_agent import AgentExecutionResult


@dataclass
class ValidationCheckResult:
    passed: bool
    errors: list[str]


class OutputValidator:
    """Validates specialist agent outputs before marking a task COMPLETED."""

    def validate(self, result: AgentExecutionResult) -> ValidationCheckResult:
        errors: list[str] = []
        if result.status != "completed":
            errors.append(f"Agent returned non-completed status '{result.status}'.")
        if not result.summary or not result.summary.strip():
            errors.append("Agent output summary is empty.")
        if not isinstance(result.structured_output, dict) or len(result.structured_output) == 0:
            errors.append("Agent structured_output is empty.")
        return ValidationCheckResult(passed=len(errors) == 0, errors=errors)


output_validator = OutputValidator()
