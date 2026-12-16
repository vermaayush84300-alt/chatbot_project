from app.execution.agents.base_agent import BaseAgent
from app.execution.specialized_agents.specialists import (
    ChiefOfStaffCoordinatorAgent,
    CompetitorAnalystAgent,
    ContentWriterAgent,
    DataAnalystAgent,
    DataVisualizationAgent,
    DeveloperAgent,
    DocumentAnalystAgent,
    FinancialAnalystAgent,
    MarketResearcherAgent,
    MarketingStrategistAgent,
    ProjectManagerAgent,
    QualityAssuranceAgent,
    ReportWriterAgent,
    ResearchAnalystAgent,
    TechnicalArchitectAgent,
)
from app.services.llm_service import LLMService, llm_service

AGENT_CLASS_MAP: dict[str, type[BaseAgent]] = {
    "chief_of_staff": ChiefOfStaffCoordinatorAgent,
    "market_researcher": MarketResearcherAgent,
    "competitor_analyst": CompetitorAnalystAgent,
    "financial_analyst": FinancialAnalystAgent,
    "marketing_strategist": MarketingStrategistAgent,
    "data_analyst": DataAnalystAgent,
    "developer_agent": DeveloperAgent,
    "report_writer": ReportWriterAgent,
    "research_analyst": ResearchAnalystAgent,
    "technical_architect": TechnicalArchitectAgent,
    "content_writer": ContentWriterAgent,
    "quality_assurance": QualityAssuranceAgent,
    "project_manager": ProjectManagerAgent,
    "data_visualization": DataVisualizationAgent,
    "document_analyst": DocumentAnalystAgent,
}


class AgentFactory:
    """Initializes specialist agent instances from agent_id with dependency injection."""

    def __init__(self, llm: LLMService | None = None) -> None:
        self.llm = llm or llm_service

    def create(self, agent_id: str) -> BaseAgent:
        cls = AGENT_CLASS_MAP.get(agent_id, ChiefOfStaffCoordinatorAgent)
        return cls(llm=self.llm)


agent_factory = AgentFactory()
