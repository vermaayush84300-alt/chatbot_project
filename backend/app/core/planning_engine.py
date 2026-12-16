from datetime import datetime, timezone
import uuid

from app.agents.registry import AgentRegistry, default_registry
from app.core.agent_selector import AgentSelector, agent_selector
from app.core.goal_extractor import GoalExtractor, goal_extractor
from app.core.instruction_parser import InstructionParser, instruction_parser
from app.core.plan_validator import PlanValidator, plan_validator
from app.core.task_decomposer import TaskDecomposer, task_decomposer
from app.schemas.planning import (
    ExecutionPlanOut,
    ParsedInstruction,
    PlanCreateRequest,
    Priority,
    TaskNode,
)
from app.services.llm_service import LLMService, llm_service


class PlanningEngine:
    """Central Intelligent Chief of Staff planning pipeline."""

    def __init__(
        self,
        parser: InstructionParser | None = None,
        extractor: GoalExtractor | None = None,
        decomposer: TaskDecomposer | None = None,
        selector: AgentSelector | None = None,
        validator: PlanValidator | None = None,
        llm: LLMService | None = None,
    ) -> None:
        self.parser = parser or instruction_parser
        self.extractor = extractor or goal_extractor
        self.decomposer = decomposer or task_decomposer
        self.selector = selector or agent_selector
        self.validator = validator or plan_validator
        self.llm = llm or llm_service

    def create_plan(
        self,
        request: PlanCreateRequest,
        registry: AgentRegistry | None = None,
    ) -> tuple[ParsedInstruction, ExecutionPlanOut]:
        reg = registry or default_registry

        # 1-2. Instruction parsing & goal extraction
        parsed = self.parser.parse(
            instruction=request.instruction,
            explicit_constraints=request.constraints,
            explicit_priority=request.priority,
            explicit_deadline=request.deadline,
            use_llm=request.use_llm,
        )
        goal = self.extractor.extract(parsed)

        # 3. Task decomposition
        decomposer = TaskDecomposer(llm=self.llm, registry=reg) if registry else self.decomposer
        summary, raw_tasks, planner_mode = decomposer.decompose(
            parsed=parsed,
            goal=goal,
            use_llm=request.use_llm,
        )

        # 4-5. Capability identification & dynamic agent selection
        assigned_tasks = self._assign_agents(raw_tasks, reg)

        # 6-7. Dependency management & DAG validation
        evaluated_tasks, report = self._evaluate_and_mark_tasks(assigned_tasks, reg)

        now = datetime.now(timezone.utc)
        provider_name, _, _ = self.llm.resolve_provider()
        if planner_mode != "llm":
            provider_name = "fallback"

        plan_id = f"plan_{uuid.uuid4().hex[:10]}"
        request_id = f"req_{uuid.uuid4().hex[:10]}"

        plan_out = ExecutionPlanOut(
            plan_id=plan_id,
            request_id=request_id,
            original_instruction=parsed.original_instruction,
            goal=goal.main_goal,
            domain=goal.domain,
            summary=summary,
            status="plan_created" if report.valid else "invalid",
            priority=parsed.priority,
            deadline=parsed.deadline,
            constraints=parsed.constraints,
            requirements=parsed.requirements,
            deliverables=goal.deliverables,
            missing_information=parsed.missing_information,
            tasks=evaluated_tasks,
            execution_order=report.dag_analysis.execution_order,
            parallel_groups=report.dag_analysis.parallel_groups,
            blocked_tasks=report.dag_analysis.blocked_tasks,
            dag_valid=report.dag_analysis.valid,
            validation_errors=report.errors,
            approval_required=True,
            planner_mode=planner_mode,
            llm_provider=provider_name,
            created_at=now,
            updated_at=now,
            approval_records=[],
        )
        return parsed, plan_out

    def re_evaluate_plan(
        self,
        existing: ExecutionPlanOut,
        updated_tasks: list[TaskNode],
        goal: str | None = None,
        summary: str | None = None,
        constraints: list[str] | None = None,
        priority: Priority | None = None,
        deadline: str | None = None,
        registry: AgentRegistry | None = None,
    ) -> ExecutionPlanOut:
        reg = registry or default_registry
        reassigned = self._assign_agents(updated_tasks, reg, preserve_explicit_agent=True)
        evaluated_tasks, report = self._evaluate_and_mark_tasks(reassigned, reg)

        return ExecutionPlanOut(
            plan_id=existing.plan_id,
            request_id=existing.request_id,
            original_instruction=existing.original_instruction,
            goal=goal if goal is not None else existing.goal,
            domain=existing.domain,
            summary=summary if summary is not None else existing.summary,
            status="edited" if report.valid else "invalid",
            priority=priority if priority is not None else existing.priority,
            deadline=deadline if deadline is not None else existing.deadline,
            constraints=constraints if constraints is not None else existing.constraints,
            requirements=existing.requirements,
            deliverables=existing.deliverables,
            missing_information=existing.missing_information,
            tasks=evaluated_tasks,
            execution_order=report.dag_analysis.execution_order,
            parallel_groups=report.dag_analysis.parallel_groups,
            blocked_tasks=report.dag_analysis.blocked_tasks,
            dag_valid=report.dag_analysis.valid,
            validation_errors=report.errors,
            approval_required=True,
            planner_mode=existing.planner_mode,
            llm_provider=existing.llm_provider,
            created_at=existing.created_at,
            updated_at=datetime.now(timezone.utc),
            approval_records=existing.approval_records,
        )

    def _assign_agents(
        self,
        tasks: list[TaskNode],
        registry: AgentRegistry,
        preserve_explicit_agent: bool = False,
    ) -> list[TaskNode]:
        updated: list[TaskNode] = []
        for task in tasks:
            preferred = task.assigned_agent if preserve_explicit_agent else None
            selection = self.selector.select_for_task(
                task,
                preferred_agent_id=preferred,
                registry_override=registry,
            )
            task_copy = task.model_copy(
                update={
                    "assigned_agent": selection.selected_agent_id,
                    "assigned_agent_name": selection.selected_agent_name,
                    "assignment_explanation": selection.explanation,
                    "missing_capabilities": selection.missing_capabilities,
                    "human_intervention_required": selection.human_intervention_required,
                }
            )
            updated.append(task_copy)
        return updated

    def _evaluate_and_mark_tasks(
        self,
        tasks: list[TaskNode],
        registry: AgentRegistry,
    ):
        report = self.validator.validate(tasks, registry_override=registry)
        blocked_set = set(report.dag_analysis.blocked_tasks)
        evaluated: list[TaskNode] = []
        for task in tasks:
            if not task.assigned_agent:
                status = "unassigned"
            elif task.task_id in blocked_set:
                status = "blocked"
            else:
                status = "pending"
            evaluated.append(task.model_copy(update={"status": status}))
        return evaluated, report


planning_engine = PlanningEngine()
