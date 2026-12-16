from sqlalchemy.orm import Session

from app.database import crud
from app.schemas.planning import AgentAvailability, AgentDefinition


class AgentRegistryAdapter:
    """Bridges Module 1's SQLite-backed AgentRegistry into Module 2 runtime."""

    def list_agents(self, db: Session) -> list[AgentDefinition]:
        return crud.list_agents_from_db(db)

    def list_available_agents(self, db: Session) -> list[AgentDefinition]:
        return [a for a in self.list_agents(db) if a.availability == AgentAvailability.active]

    def resolve_agent(self, db: Session, agent_id: str | None) -> AgentDefinition | None:
        if not agent_id:
            return None
        for agent in self.list_agents(db):
            if agent.agent_id == agent_id:
                return agent
        return None


agent_registry_adapter = AgentRegistryAdapter()
