import re
from typing import Literal
from pydantic import BaseModel, Field

from app.schemas.planning import ParsedInstruction, Priority
from app.services.llm_service import LLMService, LLMUnavailableError, llm_service

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

CAPABILITY_KEYWORDS: dict[str, tuple[str, list[str]]] = {
    "market_research": (
        "market_research",
        [
            "market",
            "industry",
            "overseas education",
            "study abroad",
            "startup",
            "audience",
            "trend",
            "university",
            "feasibility",
            "competitive landscape",
            "research the",
        ],
    ),
    "competitor_analysis": (
        "competitor_analysis",
        ["competitor", "competition", "competitive", "benchmark", "rival", "landscape"],
    ),
    "marketing_strategy": (
        "marketing_strategy",
        ["marketing", "campaign", "recruitment", "go-to-market", "gtm", "promotion", "content calendar", "branding"],
    ),
    "financial_analysis": (
        "financial_analysis",
        ["financial", "finance", "budget", "cost", "projection", "forecast", "roi", "unit economics", "feasibility"],
    ),
    "data_analysis": (
        "data_analysis",
        ["sales analysis", "sales", "spreadsheet", "funnel", "conversion", "dataset", "metrics", "kpi", "dashboard", "visualization"],
    ),
    "software_development": (
        "software_development",
        [
            "github",
            "repository",
            "code review",
            "codebase",
            "software",
            "architecture",
            "api",
            "bug",
            "technical issue",
            "backend",
            "frontend",
            "develop software",
            "develop an app",
            "build an app",
        ],
    ),
    "report_writing": (
        "report_writing",
        ["report", "summary", "document", "brief", "executive", "deliverable", "presentation", "recommendation"],
    ),
    "legal_compliance": (
        "legal_compliance",
        ["legal", "patent", "trademark", "litigation", "regulatory filing", "hipaa audit", "gdpr filing"],
    ),
    "medical_clinical": (
        "medical_clinical",
        ["clinical", "laboratory", "drug trial", "diagnose patient", "prescribe medication"],
    ),
}

DOMAIN_KEYWORDS: list[tuple[str, list[str]]] = [
    ("overseas_education", ["overseas education", "study abroad", "student recruitment", "university", "aspirations", "meetuniversity"]),
    ("software_engineering", ["github", "repository", "code review", "software", "api", "architecture"]),
    ("sales_analytics", ["sales", "conversion", "funnel", "spreadsheet", "revenue opportunity"]),
    ("financial_planning", ["financial", "projection", "budget", "forecast", "unit economics", "feasibility"]),
    ("marketing", ["marketing", "campaign", "content calendar", "branding", "go-to-market"]),
    ("startup_research", ["startup", "competitive landscape", "market opportunity", "market research"]),
]


class _LLMInstructionSchema(BaseModel):
    main_goal: str
    domain: str = "general_business"
    requirements: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    requested_deliverables: list[str] = Field(default_factory=list)
    number_of_competitors: int | None = None
    required_capabilities: list[str] = Field(default_factory=list)
    priority: Priority = Priority.medium
    deadline: str | None = None
    missing_information: list[str] = Field(default_factory=list)
    complexity: Literal["simple", "moderate", "complex"] = "moderate"


class InstructionParser:
    """Parses natural-language requests into structured planning metadata."""

    def __init__(self, llm: LLMService | None = None) -> None:
        self.llm = llm or llm_service

    def parse(
        self,
        instruction: str,
        explicit_constraints: list[str] | None = None,
        explicit_priority: Priority | None = None,
        explicit_deadline: str | None = None,
        use_llm: bool = True,
    ) -> ParsedInstruction:
        cleaned = re.sub(r"\s+", " ", instruction).strip()
        if not cleaned:
            raise ValueError("Instruction cannot be empty.")

        if use_llm and self.llm.is_llm_configured():
            try:
                return self._parse_with_llm(
                    cleaned,
                    explicit_constraints or [],
                    explicit_priority,
                    explicit_deadline,
                )
            except LLMUnavailableError:
                pass

        return self._parse_deterministic(
            cleaned,
            explicit_constraints or [],
            explicit_priority,
            explicit_deadline,
        )

    def _parse_with_llm(
        self,
        instruction: str,
        explicit_constraints: list[str],
        explicit_priority: Priority | None,
        explicit_deadline: str | None,
    ) -> ParsedInstruction:
        system_prompt = (
            "You are the Natural Language Understanding component of OpenCrewBot 2.0 Chief of Staff. "
            "Extract the user's goal, domain, requirements, constraints, deliverables, competitor count, "
            "required capabilities (using snake_case like market_research, competitor_analysis, financial_analysis, "
            "marketing_strategy, data_analysis, software_development, report_writing), priority, deadline, "
            "missing information, and complexity. Return strictly valid JSON matching the schema."
        )
        user_prompt = (
            f"Instruction: {instruction}\n"
            f"Additional constraints: {explicit_constraints}\n"
            f"Requested priority: {explicit_priority.value if explicit_priority else 'auto'}\n"
            f"Requested deadline: {explicit_deadline or 'unspecified'}"
        )
        data = self.llm.generate_structured_json(system_prompt, user_prompt, _LLMInstructionSchema)
        merged_constraints = list(dict.fromkeys([*data.get("constraints", []), *explicit_constraints]))
        return ParsedInstruction(
            original_instruction=instruction,
            main_goal=data["main_goal"],
            domain=data.get("domain", "general_business"),
            requirements=data.get("requirements", []),
            constraints=merged_constraints,
            requested_deliverables=data.get("requested_deliverables", []),
            number_of_competitors=data.get("number_of_competitors"),
            required_capabilities=data.get("required_capabilities", []),
            priority=explicit_priority or data.get("priority", Priority.medium),
            deadline=explicit_deadline or data.get("deadline"),
            missing_information=data.get("missing_information", []),
            complexity=data.get("complexity", "moderate"),
            source="llm",
            reasoning_note="Structured extraction performed by configured LLM provider.",
        )

    def _parse_deterministic(
        self,
        instruction: str,
        explicit_constraints: list[str],
        explicit_priority: Priority | None,
        explicit_deadline: str | None,
    ) -> ParsedInstruction:
        low = instruction.lower()

        # Domain detection
        domain = "general_business"
        for dom_name, terms in DOMAIN_KEYWORDS:
            if any(term in low for term in terms):
                domain = dom_name
                break

        # Competitor count detection (e.g., "5 competitors", "five edtech competitors")
        competitor_count: int | None = None
        digit_match = re.search(r"\b(\d+)\s+(?:[a-z0-9\-]+\s+){0,2}competitors?\b", low)
        if digit_match:
            competitor_count = int(digit_match.group(1))
        else:
            word_match = re.search(
                r"\b(" + "|".join(NUMBER_WORDS.keys()) + r")\s+(?:[a-z0-9\-]+\s+){0,2}competitors?\b",
                low,
            )
            if word_match:
                competitor_count = NUMBER_WORDS[word_match.group(1)]

        # Capabilities detection using word-boundary regex so 'repo' never matches 'report'
        capabilities: list[str] = []
        for cap, (_, terms) in CAPABILITY_KEYWORDS.items():
            if any(re.search(r"\b" + re.escape(term) + r"(?:s|es)?\b", low) for term in terms):
                capabilities.append(cap)

        if not capabilities:
            capabilities.append("planning")

        # Priority detection
        priority = explicit_priority
        if priority is None:
            if any(w in low for w in ["urgent", "immediately", "asap", "critical"]):
                priority = Priority.urgent
            elif any(w in low for w in ["high priority", "important", "detailed", "comprehensive"]):
                priority = Priority.high
            elif any(w in low for w in ["low priority", "whenever", "optional"]):
                priority = Priority.low
            else:
                priority = Priority.medium

        # Deadline extraction (only temporal tokens, never gerund clauses like "by researching")
        deadline = explicit_deadline
        if not deadline:
            dl_match = re.search(
                r"\b(?:by|before|within|deadline[:\s]+)\s*"
                r"((?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
                r"tomorrow|today|eod|end of (?:week|month|quarter|day)|"
                r"next (?:week|month|monday|tuesday|wednesday|thursday|friday)|"
                r"\d+\s+(?:days?|weeks?|months?)|"
                r"q[1-4](?:\s+\d{4})?|"
                r"\d{4}-\d{2}-\d{2}|"
                r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:,\s*\d{4})?))\b",
                instruction,
                flags=re.IGNORECASE,
            )
            if dl_match:
                deadline = dl_match.group(1).strip()

        # Requirements split by clauses
        clauses = [
            part.strip(" .")
            for part in re.split(r"(?:,\s*(?:and\s+)?|\band\b|;|\bthen\b)", instruction, flags=re.IGNORECASE)
            if len(part.strip(" .")) >= 4
        ]
        requirements = clauses if clauses else [instruction]

        # Deliverables
        deliverables: list[str] = []
        if "report" in low or "summary" in low or "brief" in low:
            deliverables.append("Consolidated structured report")
        if "competitor" in low:
            deliverables.append(
                f"Comparison of {competitor_count} competitors" if competitor_count else "Competitor comparison analysis"
            )
        if "marketing" in low or "campaign" in low:
            deliverables.append("Marketing strategy and campaign plan")
        if "content calendar" in low:
            deliverables.append("30-day content calendar")
        if "financial" in low or "forecast" in low or "projection" in low:
            deliverables.append("Financial projections and cost assumptions")
        if "github" in low or "repository" in low:
            deliverables.append("Repository technical audit and improvement plan")
        if not deliverables:
            deliverables.append("Structured execution plan and output specification")

        # Constraints extraction
        inline_constraints: list[str] = []
        for pattern in [r"\bwithout\s+([^,.;]+)", r"\busing only\s+([^,.;]+)", r"\bbudget(?:\s+of)?\s+([^,.;]+)"]:
            for match in re.findall(pattern, instruction, flags=re.IGNORECASE):
                inline_constraints.append(match.strip())
        constraints = list(dict.fromkeys([*explicit_constraints, *inline_constraints]))

        # Missing information checks
        missing_info: list[str] = []
        if not deadline:
            missing_info.append("Target completion deadline was not specified.")
        if ("market" in low or "competitor" in low) and not any(
            geo in low for geo in ["india", "us", "usa", "uk", "global", "europe", "asia", "overseas", "region"]
        ):
            missing_info.append("Target geography or region was not explicitly specified.")
        if ("financial" in low or "budget" in low or "projection" in low) and not re.search(r"(\$|usd|inr|eur|\d+\s*(?:month|year|quarter))", low):
            missing_info.append("Time horizon and currency for financial projections were not specified.")
        if ("sales" in low or "spreadsheet" in low) and "file" not in low and "csv" not in low and "sheet" not in low:
            missing_info.append("Specific dataset source or reporting period was not supplied.")
        if len(instruction.split()) < 5:
            missing_info.append("Instruction is brief; additional scope and success criteria may improve planning.")

        # Complexity classification
        if len(capabilities) >= 3 or len(requirements) >= 3:
            complexity: Literal["simple", "moderate", "complex"] = "complex"
        elif len(capabilities) == 2 or len(requirements) == 2:
            complexity = "moderate"
        else:
            complexity = "simple"

        main_goal = instruction.rstrip(" .!?")
        if len(main_goal) > 180:
            main_goal = requirements[0]

        return ParsedInstruction(
            original_instruction=instruction,
            main_goal=main_goal,
            domain=domain,
            requirements=requirements,
            constraints=constraints,
            requested_deliverables=deliverables,
            number_of_competitors=competitor_count,
            required_capabilities=capabilities,
            priority=priority,
            deadline=deadline,
            missing_information=missing_info,
            complexity=complexity,
            source="deterministic_fallback",
            reasoning_note=(
                "Parsed using deterministic rule-based NLU fallback (no live LLM reasoning used)."
            ),
        )


instruction_parser = InstructionParser()
