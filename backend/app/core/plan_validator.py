from dataclasses import dataclass
from app.agents.registry import AgentRegistry, default_registry
from app.core.dependency_manager import DAGAnalysisResult, dependency_manager
from app.schemas.planning import AgentAvailability, TaskNode


@dataclass
class PlanValidationReport:
    valid: bool
    dag_analysis: DAGAnalysisResult
    errors: list[str]
    warnings: list[str]


class PlanValidator:
    """Validates execution plans, DAG integrity, and agent capability assignments."""

    def __init__(self, registry: AgentRegistry | None = None) -> None:
        self.registry = registry or default_registry

    def validate(
        self,
        tasks: list[TaskNode],
        registry_override: AgentRegistry | None = None,
    ) -> PlanValidationReport:
        reg = registry_override or self.registry
        errors: list[str] = []
        warnings: list[str] = []

        if not tasks:
            errors.append("Execution plan must contain at least one task.")
            dag = DAGAnalysisResult(
                valid=False,
                execution_order=[],
                parallel_groups=[],
                blocked_tasks=[],
                errors=errors[:],
            )
            return PlanValidationReport(valid=False, dag_analysis=dag, errors=errors, warnings=warnings)

        task_dicts = [t.model_dump() for t in tasks]
        dag_analysis = dependency_manager.analyze(task_dicts)
        errors.extend(dag_analysis.errors)

        for task in tasks:
            if not task.description.strip():
                errors.append(f"Task '{task.task_id}' has an empty description.")

            if task.assigned_agent:
                agent = reg.get_agent(task.assigned_agent)
                if not agent:
                    errors.append(
                        f"Task '{task.task_id}' references unknown agent '{task.assigned_agent}'."
                    )
                elif agent.availability != AgentAvailability.active:
                    warnings.append(
                        f"Task '{task.task_id}' is assigned to '{agent.agent_name}', "
                        f"whose availability is '{agent.availability.value}'."
                    )
            else:
                warnings.append(
                    f"Task '{task.task_id}' is unassigned and requires human intervention."
                )

        return PlanValidationReport(
            valid=len(errors) == 0 and dag_analysis.valid,
            dag_analysis=dag_analysis,
            errors=errors,
            warnings=warnings,
        )


plan_validator = PlanValidator()
