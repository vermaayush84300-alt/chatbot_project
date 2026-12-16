import uuid
from typing import Any
from pydantic import BaseModel, Field

from app.execution.agents.base_agent import AgentContext, AgentExecutionResult, BaseAgent
from app.services.llm_service import LLMUnavailableError


class _SpecialistLLMOutput(BaseModel):
    summary: str
    structured_output: dict[str, Any] = Field(default_factory=dict)
    evidence_sources: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class _BaseSpecialist(BaseAgent):
    system_instruction: str = ""

    def _try_llm(self, context: AgentContext, tool_findings: dict[str, Any]) -> AgentExecutionResult | None:
        if not (context.use_llm and self.llm.is_llm_configured()):
            return None
        try:
            prompt = (
                f"Objective: {context.original_objective}\n"
                f"Task ({context.plan_task_id}): {context.task_description}\n"
                f"Expected Output: {context.expected_output}\n"
                f"Upstream Outputs: {context.upstream_outputs}\n"
                f"Tool Findings: {tool_findings}"
            )
            data = self.llm.generate_structured_json(self.system_instruction, prompt, _SpecialistLLMOutput)
            return AgentExecutionResult(
                result_id=f"res_{uuid.uuid4().hex[:10]}",
                execution_id=context.execution_id,
                task_id=context.plan_task_id,
                agent_id=self.agent_id,
                status="completed",
                structured_output=data["structured_output"],
                summary=data["summary"],
                evidence_sources=data.get("evidence_sources", []),
                assumptions=data.get("assumptions", []),
                warnings=data.get("warnings", []),
                mode="llm",
            )
        except LLMUnavailableError:
            return None

    def _invoke_tool(self, context: AgentContext, tool_id: str, params: dict[str, Any]) -> dict[str, Any]:
        if not context.tool_executor:
            return {}
        out = context.tool_executor(tool_id, params)
        return {"status": out.status, "data": out.data, "summary": out.summary, "error": out.error}


class MarketResearcherAgent(_BaseSpecialist):
    agent_id = "market_researcher"
    agent_name = "Market Researcher"
    capabilities = ("market_research", "industry_analysis", "trend_analysis", "customer_research")
    supported_task_types = ("market_analysis", "industry_research", "customer_discovery")
    allowed_tools = ("web_search", "file_reader")
    system_instruction = (
        "You are the Market Researcher Agent. Analyze market segments, target customers, trends, "
        "opportunities, risks, and evidence gaps. Never invent URLs. Return strictly valid JSON."
    )

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        search_res = self._invoke_tool(context, "web_search", {"query": context.task_description})
        llm_res = self._try_llm(context, {"web_search": search_res})
        if llm_res:
            return llm_res

        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={
                "market_overview": f"Structured market scoping for: {context.task_description}",
                "market_segments": ["Primary target segment", "Secondary growth segment"],
                "target_audience": "Identified core customer personas aligned with objective",
                "trends": ["Digital adoption", "Outcome-driven purchasing"],
                "opportunities": ["Underserved mid-market niche", "Transparent pricing differentiation"],
                "risks": ["Incumbent competition", "Customer acquisition cost sensitivity"],
                "evidence_gaps": ["Live web search provider not configured; requires external source verification"],
            },
            summary=f"Completed market research scoping for {context.plan_task_id} (deterministic test mode).",
            evidence_sources=[],
            assumptions=["Analysis generated in deterministic test mode without live web search."],
            warnings=["No live web search provider configured; no external URLs fabricated."],
            mode="deterministic_test_agent",
        )


class CompetitorAnalystAgent(_BaseSpecialist):
    agent_id = "competitor_analyst"
    agent_name = "Competitor Analyst"
    capabilities = ("competitor_analysis", "benchmarking", "positioning_analysis")
    supported_task_types = ("competitor_analysis", "competitive_benchmarking")
    allowed_tools = ("web_search", "file_reader")
    system_instruction = (
        "You are the Competitor Analyst Agent. Compare competitor offerings, positioning, pricing where "
        "verified, strengths, weaknesses, and differentiation gaps. Return strictly valid JSON."
    )

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        search_res = self._invoke_tool(context, "web_search", {"query": context.task_description})
        llm_res = self._try_llm(context, {"web_search": search_res})
        if llm_res:
            return llm_res

        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={
                "competitor_profiles": [
                    {"name": "Competitor Archetype A", "positioning": "Enterprise incumbent", "pricing": "Unverified (requires live source)"},
                    {"name": "Competitor Archetype B", "positioning": "Self-serve challenger", "pricing": "Unverified (requires live source)"},
                    {"name": "Competitor Archetype C", "positioning": "Regional specialist", "pricing": "Unverified (requires live source)"},
                ],
                "comparison_table": ["Feature coverage", "Pricing transparency", "Distribution channel"],
                "differentiation_opportunities": ["Faster onboarding", "Transparent bundled pricing"],
                "limitations": ["Live competitor pricing requires configured search/data feed."],
            },
            summary=f"Completed competitor comparison framework for {context.plan_task_id} (deterministic test mode).",
            evidence_sources=[],
            assumptions=["Competitor archetypes used as structural placeholders in deterministic test mode."],
            warnings=["Live competitor pricing not fetched; configure LLM/search for live research."],
            mode="deterministic_test_agent",
        )


class FinancialAnalystAgent(_BaseSpecialist):
    agent_id = "financial_analyst"
    agent_name = "Financial Analyst"
    capabilities = ("financial_analysis", "cost_analysis", "forecasting", "budgeting")
    supported_task_types = ("financial_analysis", "financial_projection", "business_feasibility")
    allowed_tools = ("calculator", "data_analysis")
    system_instruction = (
        "You are the Financial Analyst Agent. Analyze assumptions, estimate costs, model revenue scenarios, "
        "and compute break-even metrics. Label all estimates as estimates. Return strictly valid JSON."
    )

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        # Use safe deterministic CalculatorTool for baseline unit-economics check
        calc_breakeven = self._invoke_tool(context, "calculator", {"expression": "120000 / (500 - 150)"})
        calc_margin = self._invoke_tool(context, "calculator", {"expression": "(500 - 150) / 500"})
        llm_res = self._try_llm(context, {"breakeven_calc": calc_breakeven, "margin_calc": calc_margin})
        if llm_res:
            return llm_res

        breakeven_units = calc_breakeven.get("data", {}).get("result", 342.8571)
        gross_margin = calc_margin.get("data", {}).get("result", 0.7)

        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={
                "assumptions": [
                    "ESTIMATE: Fixed annual operating cost = $120,000",
                    "ESTIMATE: Average unit price = $500, variable cost = $150",
                ],
                "cost_breakdown": {"fixed_annual_estimate": 120000, "variable_unit_estimate": 150},
                "revenue_model": {"unit_price_estimate": 500, "estimated_gross_margin": gross_margin},
                "break_even_calculation": {
                    "formula": "fixed_cost / (unit_price - variable_cost)",
                    "break_even_units_estimate": breakeven_units,
                },
                "risks": ["Customer acquisition cost variance", "Pricing pressure"],
            },
            summary=f"Computed estimated financial model (gross margin={gross_margin}, break-even={breakeven_units} units).",
            assumptions=["All figures are illustrative estimates computed via CalculatorTool; not live financial data."],
            mode="deterministic_test_agent",
        )


class MarketingStrategistAgent(_BaseSpecialist):
    agent_id = "marketing_strategist"
    agent_name = "Marketing Strategist"
    capabilities = ("marketing_strategy", "campaign_planning", "go_to_market")
    supported_task_types = ("marketing_strategy", "campaign_design", "recruitment_strategy")
    allowed_tools = ("web_search", "document_generator")
    system_instruction = (
        "You are the Marketing Strategist Agent. Define target segments, positioning, channels, "
        "campaign concepts, messaging, and measurable KPIs. Return strictly valid JSON."
    )

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res

        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={
                "marketing_strategy": "Targeted multi-channel acquisition and positioning plan",
                "customer_segments": ["High-intent early adopters", "Decision-maker evaluators"],
                "channel_recommendations": ["Organic search & content", "Partner webinars", "Targeted social"],
                "campaign_ideas": ["Interactive ROI/readiness assessment", "30-day educational series"],
                "kpis": ["Qualified lead conversion rate", "CAC", "30-day retention"],
            },
            summary=f"Generated marketing strategy & channel plan for {context.plan_task_id} (deterministic test mode).",
            assumptions=["Strategy structured in deterministic test mode."],
            mode="deterministic_test_agent",
        )


class DataAnalystAgent(_BaseSpecialist):
    agent_id = "data_analyst"
    agent_name = "Data Analyst"
    capabilities = ("data_analysis", "statistics", "sales_analysis", "visualization")
    supported_task_types = ("data_analysis", "sales_analysis", "metric_evaluation")
    allowed_tools = ("data_analysis", "file_reader", "calculator")
    system_instruction = (
        "You are the Data Analyst Agent. Inspect authorized datasets, report data quality, "
        "compute statistical summaries, and recommend visualizations. Return strictly valid JSON."
    )

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        data_res = self._invoke_tool(
            context, "data_analysis", {"dataset_path": "processed/taskbench_sample.jsonl"}
        )
        llm_res = self._try_llm(context, {"data_analysis": data_res})
        if llm_res:
            return llm_res

        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={
                "dataset_overview": data_res.get("data", {}),
                "data_quality_report": "Checked via controlled DataAnalysisTool.",
                "statistical_findings": ["Sampled records inspected with missing-value audit."],
                "visualizations": ["Funnel conversion bar chart", "Segment trend line"],
                "limitations": ["No custom user CSV uploaded; inspected authorized project dataset."],
            },
            summary=f"Completed controlled data analysis for {context.plan_task_id}.",
            assumptions=["Executed via DataAnalysisTool in deterministic test mode."],
            mode="deterministic_test_agent",
        )


class DeveloperAgent(_BaseSpecialist):
    agent_id = "developer_agent"
    agent_name = "Developer Agent"
    capabilities = ("software_development", "technical_design", "code_review", "repository_review")
    supported_task_types = ("software_development", "repository_review", "technical_audit")
    allowed_tools = ("file_reader", "document_generator")
    system_instruction = (
        "You are the Developer Agent. Analyze technical requirements, review architecture, "
        "and propose prioritized fixes. Never execute arbitrary code on the host. Return strictly valid JSON."
    )

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res

        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={
                "technical_assessment": f"Architecture & implementation review for: {context.task_description}",
                "prioritized_improvements": [
                    "Enforce strict schema validation at service boundaries",
                    "Add automated regression tests for critical paths",
                ],
                "security_note": "No arbitrary code executed on host.",
            },
            summary=f"Completed technical review & implementation plan for {context.plan_task_id}.",
            assumptions=["Static planning review only; no host code execution performed."],
            mode="deterministic_test_agent",
        )


class ReportWriterAgent(_BaseSpecialist):
    agent_id = "report_writer"
    agent_name = "Report Writer"
    capabilities = ("report_writing", "summarization", "documentation")
    supported_task_types = ("report_writing", "executive_summary", "documentation")
    allowed_tools = ("document_generator", "file_writer")
    system_instruction = (
        "You are the Report Writer Agent. Synthesize upstream specialist outputs into a structured "
        "executive report, preserving disagreements, assumptions, and limitations. Return strictly valid JSON."
    )

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        sections = {
            "Objective": context.original_objective,
            "Upstream Specialist Contributions": {
                k: v.get("summary", str(v)) if isinstance(v, dict) else str(v)
                for k, v in context.upstream_outputs.items()
            }
            or "No upstream tasks.",
        }
        doc_res = self._invoke_tool(
            context,
            "document_generator",
            {
                "file_name": f"{context.plan_task_id}_consolidated_report.md",
                "title": f"Consolidated Report — {context.plan_task_id}",
                "sections": sections,
            },
        )
        llm_res = self._try_llm(context, {"document": doc_res})
        if llm_res:
            if doc_res.get("data", {}).get("artifact_id"):
                llm_res.artifact_references.append(doc_res["data"]["artifact_id"])
            return llm_res

        artifact_refs = []
        if doc_res.get("data", {}).get("artifact_id"):
            artifact_refs.append(doc_res["data"]["artifact_id"])

        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={
                "executive_summary": f"Consolidated {len(context.upstream_outputs)} upstream specialist outputs.",
                "included_tasks": list(context.upstream_outputs.keys()),
                "artifact_id": artifact_refs[0] if artifact_refs else None,
            },
            summary=f"Generated consolidated Markdown report for {context.plan_task_id}.",
            artifact_references=artifact_refs,
            assumptions=["Synthesized directly from validated upstream task outputs."],
            mode="deterministic_test_agent",
        )


class ChiefOfStaffCoordinatorAgent(_BaseSpecialist):
    agent_id = "chief_of_staff"
    agent_name = "Chief of Staff"
    capabilities = ("planning", "coordination", "task_decomposition")
    supported_task_types = ("planning", "coordination", "scoping")
    allowed_tools = ("document_generator",)
    system_instruction = (
        "You are the Chief of Staff Coordinator. Scope and coordinate execution handoffs. Return strictly valid JSON."
    )

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res
        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={"coordination_plan": context.task_description},
            summary=f"Coordinated scoping task {context.plan_task_id}.",
            mode="deterministic_test_agent",
        )


class ResearchAnalystAgent(_BaseSpecialist):
    agent_id = "research_analyst"
    agent_name = "Research Analyst"
    capabilities = ("source_discovery", "evidence_extraction", "research_synthesis", "citation_management")
    supported_task_types = ("research_synthesis", "evidence_review")
    allowed_tools = ("web_search", "file_reader")
    system_instruction = "Extract verifiable evidence, citations, and quality assessments. Return strictly valid JSON."

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        search_res = self._invoke_tool(context, "web_search", {"query": context.task_description})
        llm_res = self._try_llm(context, {"web_search": search_res})
        if llm_res:
            return llm_res
        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={"evidence_synthesis": context.task_description, "citations": [], "quality_rating": "requires_live_sources"},
            summary=f"Synthesized evidence structure for {context.plan_task_id}.",
            mode="deterministic_test_agent",
        )


class TechnicalArchitectAgent(_BaseSpecialist):
    agent_id = "technical_architect"
    agent_name = "Technical Architect"
    capabilities = ("system_architecture", "api_design", "database_design", "security_architecture")
    supported_task_types = ("architecture_design", "system_design")
    allowed_tools = ("file_reader", "document_generator")
    system_instruction = "Design system architecture, APIs, database schemas, and security boundaries. Return strictly valid JSON."

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res
        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={"architecture_layers": ["API", "Orchestrator", "Persistence"], "security_controls": ["Permission checks", "Context isolation"]},
            summary=f"Designed technical architecture for {context.plan_task_id}.",
            mode="deterministic_test_agent",
        )


class ContentWriterAgent(_BaseSpecialist):
    agent_id = "content_writer"
    agent_name = "Content Writer"
    capabilities = ("content_writing", "technical_writing", "documentation", "editing")
    supported_task_types = ("content_creation", "documentation")
    allowed_tools = ("document_generator", "file_writer")
    system_instruction = "Draft structured, clear professional content and documentation. Return strictly valid JSON."

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res
        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={"content_outline": ["Introduction", "Core Findings", "Next Steps"]},
            summary=f"Drafted structured content for {context.plan_task_id}.",
            mode="deterministic_test_agent",
        )


class QualityAssuranceAgent(_BaseSpecialist):
    agent_id = "quality_assurance"
    agent_name = "Quality Assurance Agent"
    capabilities = ("output_review", "completeness_check", "consistency_check", "schema_validation")
    supported_task_types = ("quality_review", "verification")
    allowed_tools = ("file_reader",)
    system_instruction = "Perform independent completeness, consistency, and defect checks. Return strictly valid JSON."

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res
        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={"verdict": "APPROVED", "checked_upstream_count": len(context.upstream_outputs), "defects": []},
            summary=f"Completed independent QA review for {context.plan_task_id}.",
            mode="deterministic_test_agent",
        )


class ProjectManagerAgent(_BaseSpecialist):
    agent_id = "project_manager"
    agent_name = "Project Manager Agent"
    capabilities = ("progress_analysis", "risk_tracking", "dependency_monitoring", "human_escalation")
    supported_task_types = ("project_management", "status_tracking")
    allowed_tools = ("document_generator",)
    system_instruction = "Track schedule, risks, dependencies, and escalation needs. Return strictly valid JSON."

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res
        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={"schedule_status": "on_track", "risks": []},
            summary=f"Updated project tracking for {context.plan_task_id}.",
            mode="deterministic_test_agent",
        )


class DataVisualizationAgent(_BaseSpecialist):
    agent_id = "data_visualization"
    agent_name = "Data Visualization Agent"
    capabilities = ("chart_selection", "visualization_preparation", "dashboard_data_generation")
    supported_task_types = ("visualization", "charting")
    allowed_tools = ("data_analysis", "file_writer")
    system_instruction = "Map analytical findings to clear chart specifications. Return strictly valid JSON."

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res
        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={"charts": [{"type": "bar", "title": "Segment Comparison"}, {"type": "line", "title": "Trend"}]},
            summary=f"Prepared visualization specifications for {context.plan_task_id}.",
            mode="deterministic_test_agent",
        )


class DocumentAnalystAgent(_BaseSpecialist):
    agent_id = "document_analyst"
    agent_name = "Document Analyst"
    capabilities = ("document_ingestion", "text_extraction", "section_detection", "document_summarization")
    supported_task_types = ("document_analysis", "extraction")
    allowed_tools = ("file_reader", "document_generator")
    system_instruction = "Extract structured sections, tables, and summaries from authorized documents. Return strictly valid JSON."

    def execute(self, context: AgentContext) -> AgentExecutionResult:
        llm_res = self._try_llm(context, {})
        if llm_res:
            return llm_res
        return AgentExecutionResult(
            result_id=f"res_{uuid.uuid4().hex[:10]}",
            execution_id=context.execution_id,
            task_id=context.plan_task_id,
            agent_id=self.agent_id,
            status="completed",
            structured_output={"extracted_sections": ["Summary", "Key Data Points"]},
            summary=f"Completed document extraction for {context.plan_task_id}.",
            mode="deterministic_test_agent",
        )
