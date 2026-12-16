import json
import logging
from pathlib import Path
from typing import Iterable

from app.schemas.planning import (
    AgentAvailability,
    AgentCreateRequest,
    AgentDefinition,
    AgentUpdateRequest,
)

logger = logging.getLogger(__name__)

CONFIG_DIR = Path(__file__).resolve().parent / "configurations"


class AgentRegistry:
    """Dynamic registry for planning-level OpenCrewBot agents."""

    def __init__(self, config_dir: Path | None = None) -> None:
        self._config_dir = config_dir or CONFIG_DIR
        self._agents: dict[str, AgentDefinition] = {}
        self.load_default_configurations()

    def load_default_configurations(self) -> None:
        if not self._config_dir.exists():
            logger.warning("Agent configuration directory does not exist: %s", self._config_dir)
            return
        for path in sorted(self._config_dir.glob("*.json")):
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            agent = AgentDefinition(**data)
            self._agents[agent.agent_id] = agent

    def register_agent(self, payload: AgentCreateRequest) -> AgentDefinition:
        agent_id = payload.agent_id
        if not agent_id:
            agent_id = "_".join(payload.agent_name.lower().split())
            agent_id = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in agent_id).strip("_")
        if agent_id in self._agents:
            raise ValueError(f"Agent '{agent_id}' is already registered.")
        agent = AgentDefinition(
            agent_id=agent_id,
            agent_name=payload.agent_name.strip(),
            description=payload.description.strip(),
            capabilities=[c.strip().lower().replace(" ", "_") for c in payload.capabilities if c.strip()],
            supported_task_types=[t.strip().lower().replace(" ", "_") for t in payload.supported_task_types if t.strip()],
            required_input=[r.strip() for r in payload.required_input if r.strip()],
            expected_output=payload.expected_output.strip(),
            availability=payload.availability,
            permissions=[p.strip().lower().replace(" ", "_") for p in payload.permissions if p.strip()],
        )
        self._agents[agent.agent_id] = agent
        return agent

    def upsert_agent(self, agent: AgentDefinition) -> AgentDefinition:
        self._agents[agent.agent_id] = agent
        return agent

    def update_agent(self, agent_id: str, payload: AgentUpdateRequest) -> AgentDefinition:
        existing = self._agents.get(agent_id)
        if not existing:
            raise KeyError(f"Agent '{agent_id}' not found.")
        updated_data = existing.model_dump()
        for field, value in payload.model_dump(exclude_unset=True).items():
            if value is not None:
                updated_data[field] = value
        updated = AgentDefinition(**updated_data)
        self._agents[agent_id] = updated
        return updated

    def get_agent(self, agent_id: str) -> AgentDefinition | None:
        return self._agents.get(agent_id)

    def list_agents(self, active_only: bool = False) -> list[AgentDefinition]:
        agents = list(self._agents.values())
        if active_only:
            agents = [a for a in agents if a.availability == AgentAvailability.active]
        return agents

    def search_by_capability(self, capability: str, active_only: bool = False) -> list[AgentDefinition]:
        target = capability.strip().lower().replace(" ", "_")
        matches: list[AgentDefinition] = []
        for agent in self.list_agents(active_only=active_only):
            if target in agent.capabilities or target in agent.supported_task_types:
                matches.append(agent)
        return matches

    def check_availability(self, agent_id: str) -> bool:
        agent = self._agents.get(agent_id)
        return bool(agent and agent.availability == AgentAvailability.active)

    def find_matching_agents(
        self,
        required_capabilities: Iterable[str],
        task_type: str | None = None,
        required_permissions: Iterable[str] | None = None,
        active_only: bool = True,
    ) -> list[tuple[AgentDefinition, int, list[str]]]:
        req_caps = {c.strip().lower().replace(" ", "_") for c in required_capabilities if c and c.strip()}
        req_perms = {p.strip().lower().replace(" ", "_") for p in (required_permissions or []) if p and p.strip()}
        norm_type = task_type.strip().lower().replace(" ", "_") if task_type else ""

        ranked: list[tuple[AgentDefinition, int, list[str]]] = []
        for agent in self.list_agents(active_only=active_only):
            if req_perms and not req_perms.issubset(set(agent.permissions)):
                continue
            cap_overlap = req_caps & set(agent.capabilities)
            type_match = 1 if norm_type and norm_type in set(agent.supported_task_types) else 0
            score = len(cap_overlap) * 2 + type_match * 2
            if score > 0:
                missing = sorted(req_caps - set(agent.capabilities))
                ranked.append((agent, score, missing))

        ranked.sort(key=lambda item: (-item[1], len(item[2]), item[0].agent_id))
        return ranked

    def identify_missing_capabilities(self, required_capabilities: Iterable[str]) -> list[str]:
        req_caps = {c.strip().lower().replace(" ", "_") for c in required_capabilities if c and c.strip()}
        available_caps: set[str] = set()
        for agent in self.list_agents(active_only=True):
            available_caps.update(agent.capabilities)
        return sorted(req_caps - available_caps)


default_registry = AgentRegistry()
