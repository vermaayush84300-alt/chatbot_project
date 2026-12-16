from pydantic import BaseModel, Field

from app.agents.registry import AgentRegistry, default_registry
from app.schemas.planning import ExtractedGoal, ParsedInstruction, Priority, TaskNode
from app.services.llm_service import LLMService, LLMUnavailableError, llm_service


class _LLMTaskItem(BaseModel):
    task_id: str
    description: str
    objective: str = ""
    task_type: str = "general"
    required_capabilities: list[str] = Field(default_factory=list)
    required_inputs: list[str] = Field(default_factory=list)
    expected_output: str = "Task deliverable"
    depends_on: list[str] = Field(default_factory=list)
    priority: Priority = Priority.medium
    complexity: str = "medium"
    validation_criteria: list[str] = Field(default_factory=list)


class _LLMDecompositionResult(BaseModel):
    summary: str
    tasks: list[_LLMTaskItem] = Field(min_length=1)


class TaskDecomposer:
    """Decomposes parsed user instructions and goals into dependency-aware subtasks."""

    def __init__(self, llm: LLMService | None = None, registry: AgentRegistry | None = None) -> None:
        self.llm = llm or llm_service
        self.registry = registry or default_registry

    def decompose(
        self,
        parsed: ParsedInstruction,
        goal: ExtractedGoal,
        use_llm: bool = True,
    ) -> tuple[str, list[TaskNode], str]:
        """Return (plan_summary, tasks, planner_mode)."""
        if use_llm and self.llm.is_llm_configured():
            try:
                return self._decompose_with_llm(parsed, goal)
            except LLMUnavailableError:
                pass

        return self._decompose_deterministic(parsed, goal)

    def _decompose_with_llm(
        self,
        parsed: ParsedInstruction,
        goal: ExtractedGoal,
    ) -> tuple[str, list[TaskNode], str]:
        agent_catalog = [
            {
                "agent_id": a.agent_id,
                "agent_name": a.agent_name,
                "capabilities": a.capabilities,
                "supported_task_types": a.supported_task_types,
                "availability": a.availability.value,
            }
            for a in self.registry.list_agents()
        ]
        system_prompt = (
            "You are the Task Decomposition Engine for OpenCrewBot 2.0 Intelligent Chief of Staff. "
            "Break the user's goal into concise, non-redundant subtasks with task_id values T1, T2, ... "
            "Do NOT create unnecessary tasks. Identify true sequential dependencies and allow independent "
            "tasks to run in parallel (empty depends_on or shared upstream parent). "
            "Do NOT invent cycles. Only generate planning tasks; do not claim tasks were executed. "
            "Return strictly valid JSON."
        )
        user_prompt = (
            f"Original instruction: {parsed.original_instruction}\n"
            f"Main goal: {goal.main_goal}\n"
            f"Domain: {goal.domain}\n"
            f"Requirements: {parsed.requirements}\n"
            f"Constraints: {parsed.constraints}\n"
            f"Deliverables: {goal.deliverables}\n"
            f"Competitor count: {parsed.number_of_competitors}\n"
            f"Priority: {parsed.priority.value}\n"
            f"Available agent catalog: {agent_catalog}"
        )
        data = self.llm.generate_structured_json(system_prompt, user_prompt, _LLMDecompositionResult)
        tasks: list[TaskNode] = []
        for item in data["tasks"]:
            complexity = item["complexity"] if item["complexity"] in {"low", "medium", "high"} else "medium"
            tasks.append(
                TaskNode(
                    task_id=item["task_id"],
                    description=item["description"],
                    objective=item.get("objective") or item["description"],
                    task_type=item.get("task_type") or "general",
                    required_capabilities=item.get("required_capabilities") or ["planning"],
                    required_inputs=item.get("required_inputs") or ["User brief"],
                    expected_output=item.get("expected_output") or "Structured subtask deliverable",
                    depends_on=item.get("depends_on") or [],
                    priority=item.get("priority") or parsed.priority,
                    complexity=complexity,
                    validation_criteria=item.get("validation_criteria") or ["Matches task objective and constraints"],
                    status="pending",
                )
            )
        return data["summary"], tasks, "llm"

    def _decompose_deterministic(
        self,
        parsed: ParsedInstruction,
        goal: ExtractedGoal,
    ) -> tuple[str, list[TaskNode], str]:
        low = parsed.original_instruction.lower()
        caps = set(parsed.required_capabilities)
        tasks: list[TaskNode] = []
        idx = 1

        def next_id() -> str:
            nonlocal idx
            tid = f"T{idx}"
            idx += 1
            return tid

        market_tid: str | None = None
        competitor_tid: str | None = None
        parallel_research_tids: list[str] = []

        # 1. Domain / Market / Audience research
        if "market_research" in caps:
            market_tid = next_id()
            domain_label = parsed.domain.replace("_", " ")
            desc = (
                f"Collect market intelligence and industry trends for {domain_label}."
                if domain_label != "general business"
                else f"Collect market information and audience insights for: {goal.main_goal}."
            )
            tasks.append(
                TaskNode(
                    task_id=market_tid,
                    description=desc,
                    objective="Establish market size, growth drivers, customer segments, and evidence sources.",
                    task_type="market_analysis",
                    required_capabilities=["market_research", "industry_analysis", "trend_analysis"],
                    required_inputs=["Target domain", "Geographic/segment scope", *parsed.constraints],
                    expected_output="Market research findings and segment insights",
                    depends_on=[],
                    priority=parsed.priority,
                    complexity="medium",
                    validation_criteria=["Covers target market trends and cites verifiable assumptions"],
                )
            )
            parallel_research_tids.append(market_tid)

        # 2. Competitor analysis (depends on market research if market research exists)
        if "competitor_analysis" in caps:
            competitor_tid = next_id()
            count_text = f"{parsed.number_of_competitors} " if parsed.number_of_competitors else "key "
            deps = [market_tid] if market_tid else []
            tasks.append(
                TaskNode(
                    task_id=competitor_tid,
                    description=f"Identify {count_text}competitors and benchmark their offerings and positioning.",
                    objective=f"Map {count_text.strip()} competitors with pricing, strengths, and positioning gaps.",
                    task_type="competitor_analysis",
                    required_capabilities=["competitor_analysis", "benchmarking"],
                    required_inputs=["Market research findings"] if market_tid else ["Domain brief"],
                    expected_output="Structured competitor comparison matrix",
                    depends_on=deps,
                    priority=parsed.priority,
                    complexity="medium",
                    validation_criteria=[
                        f"Includes {parsed.number_of_competitors} competitors"
                        if parsed.number_of_competitors
                        else "Covers direct and indirect competitors",
                        "Documents positioning and pricing",
                    ],
                )
            )
            parallel_research_tids.append(competitor_tid)

        # 3. Marketing strategy / campaign planning
        if "marketing_strategy" in caps:
            mkt_tid = next_id()
            deps = [competitor_tid] if competitor_tid else ([market_tid] if market_tid else [])
            if "content calendar" in low:
                desc = "Develop marketing campaign concepts, audience messaging, and a 30-day content calendar."
            elif competitor_tid:
                desc = "Analyze competitor marketing strategies and formulate differentiation & channel strategy."
            else:
                desc = "Develop marketing strategy, target audience positioning, and acquisition channels."
            tasks.append(
                TaskNode(
                    task_id=mkt_tid,
                    description=desc,
                    objective="Define target messaging, channel mix, and actionable campaign plan.",
                    task_type="marketing_strategy",
                    required_capabilities=["marketing_strategy", "campaign_planning"],
                    required_inputs=[
                        "Competitor matrix" if competitor_tid else "Market/audience brief",
                    ],
                    expected_output="Marketing strategy and campaign plan",
                    depends_on=deps,
                    priority=parsed.priority,
                    complexity="high" if "content calendar" in low else "medium",
                    validation_criteria=["Aligns channels with target audience and constraints"],
                )
            )
            parallel_research_tids.append(mkt_tid)

        # 4. Data / Sales analysis (can run in parallel with market/tech streams if independent)
        if "data_analysis" in caps:
            data_tid = next_id()
            tasks.append(
                TaskNode(
                    task_id=data_tid,
                    description="Analyze quantitative metrics, conversion bottlenecks, and segment performance.",
                    objective="Identify data-driven bottlenecks, segment trends, and visualization requirements.",
                    task_type="data_analysis",
                    required_capabilities=["data_analysis", "sales_analysis", "visualization"],
                    required_inputs=["Sales/operational dataset", "KPI definitions"],
                    expected_output="Quantitative findings, funnel metrics, and visualization plan",
                    depends_on=[],
                    priority=parsed.priority,
                    complexity="medium",
                    validation_criteria=["Metrics reconcile cleanly and highlight actionable bottlenecks"],
                )
            )
            parallel_research_tids.append(data_tid)

        # 5. Financial analysis (depends on market/data if present, or runs in parallel with tech)
        if "financial_analysis" in caps:
            fin_tid = next_id()
            fin_deps = [t for t in [market_tid] if t]
            tasks.append(
                TaskNode(
                    task_id=fin_tid,
                    description="Build financial projections, cost structure assumptions, and feasibility evaluation.",
                    objective="Model revenue drivers, cost assumptions, and financial feasibility.",
                    task_type="financial_analysis",
                    required_capabilities=["financial_analysis", "forecasting", "cost_analysis"],
                    required_inputs=["Market sizing assumptions" if market_tid else "Business assumptions"],
                    expected_output="Financial projection model and feasibility summary",
                    depends_on=fin_deps,
                    priority=parsed.priority,
                    complexity="high",
                    validation_criteria=["States assumptions explicitly and checks unit economics"],
                )
            )
            parallel_research_tids.append(fin_tid)

        # 6. Software development / GitHub repository review (independent parallel stream unless scoped otherwise)
        if "software_development" in caps:
            dev_tid = next_id()
            is_repo = "github" in low or "repository" in low or "code review" in low
            tasks.append(
                TaskNode(
                    task_id=dev_tid,
                    description=(
                        "Inspect repository architecture, identify technical issues, and prioritize improvements."
                        if is_repo
                        else "Define technical architecture, engineering milestones, and verification plan."
                    ),
                    objective="Produce technical findings and prioritized engineering tasks.",
                    task_type="repository_review" if is_repo else "software_development",
                    required_capabilities=(
                        ["repository_review", "code_review", "software_development"]
                        if is_repo
                        else ["software_development", "technical_design", "testing"]
                    ),
                    required_inputs=["Repository source/metadata" if is_repo else "Functional requirements"],
                    expected_output="Technical audit & engineering implementation plan",
                    depends_on=[],
                    priority=parsed.priority,
                    complexity="high",
                    validation_criteria=["Issues are prioritized by severity and include verification steps"],
                )
            )
            parallel_research_tids.append(dev_tid)

        # 7. Unmatched specialized capabilities (e.g. legal compliance or clinical medical requests)
        if "legal_compliance" in caps:
            leg_tid = next_id()
            tasks.append(
                TaskNode(
                    task_id=leg_tid,
                    description="Conduct formal legal compliance audit and regulatory filing assessment.",
                    objective="Assess statutory compliance and legal filing requirements.",
                    task_type="legal_audit",
                    required_capabilities=["legal_compliance_audit", "patent_filing"],
                    required_inputs=["Jurisdiction", "Corporate legal documentation"],
                    expected_output="Legal compliance assessment",
                    depends_on=[],
                    priority=parsed.priority,
                    complexity="high",
                    validation_criteria=["Requires qualified legal review"],
                )
            )
            parallel_research_tids.append(leg_tid)

        if "medical_clinical" in caps:
            med_tid = next_id()
            tasks.append(
                TaskNode(
                    task_id=med_tid,
                    description="Evaluate clinical trial protocol and laboratory diagnostic requirements.",
                    objective="Review clinical trial safety and laboratory validation.",
                    task_type="clinical_evaluation",
                    required_capabilities=["clinical_lab_testing", "medical_diagnosis"],
                    required_inputs=["Clinical protocol"],
                    expected_output="Clinical evaluation brief",
                    depends_on=[],
                    priority=parsed.priority,
                    complexity="high",
                    validation_criteria=["Requires licensed clinical oversight"],
                )
            )
            parallel_research_tids.append(med_tid)

        # 8. Simple general fallback if no domain capability matched
        if not tasks:
            scope_tid = next_id()
            tasks.append(
                TaskNode(
                    task_id=scope_tid,
                    description=f"Scope requirements and structure execution plan for: {goal.main_goal}.",
                    objective="Clarify deliverables, constraints, and required resources.",
                    task_type="planning",
                    required_capabilities=["planning", "task_decomposition"],
                    required_inputs=["User instruction"],
                    expected_output="Scoped work breakdown",
                    depends_on=[],
                    priority=parsed.priority,
                    complexity="low",
                    validation_criteria=["Captures user goal and constraints"],
                )
            )
            parallel_research_tids.append(scope_tid)

        # 9. Final synthesis / report task when requested or when multiple upstream tasks exist
        wants_report = "report_writing" in caps or len(tasks) > 1
        if wants_report:
            report_tid = next_id()
            all_upstream = [t.task_id for t in tasks]
            tasks.append(
                TaskNode(
                    task_id=report_tid,
                    description="Consolidate upstream findings into a structured final report and recommendations.",
                    objective="Synthesize all specialist outputs into an executive-ready deliverable.",
                    task_type="report_writing",
                    required_capabilities=["report_writing", "summarization"],
                    required_inputs=[f"Outputs from {', '.join(all_upstream)}"],
                    expected_output="Final consolidated executive report",
                    depends_on=all_upstream,
                    priority=parsed.priority,
                    complexity="medium",
                    validation_criteria=[
                        "Integrates all upstream task outputs",
                        "Includes actionable recommendations and assumptions",
                    ],
                )
            )

        summary = (
            f"Decomposed '{goal.main_goal}' into {len(tasks)} tasks using deterministic fallback "
            f"({parsed.domain.replace('_', ' ')} domain)."
        )
        return summary, tasks, "deterministic_fallback"


task_decomposer = TaskDecomposer()
