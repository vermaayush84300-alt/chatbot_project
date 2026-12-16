from dataclasses import dataclass
from app.agents.registry import AgentRegistry, default_registry
from app.schemas.planning import AgentAvailability, AgentDefinition, TaskNode


@dataclass
class AgentSelectionResult:
    selected_agent_id: str | None
    selected_agent_name: str | None
    explanation: str
    missing_capabilities: list[str]
    human_intervention_required: bool


class AgentSelector:
    """Capability-based dynamic agent selection engine."""

    def __init__(self, registry: AgentRegistry | None = None) -> None:
        self.registry = registry or default_registry

    def select_for_task(
        self,
        task: TaskNode,
        preferred_agent_id: str | None = None,
        required_permissions: list[str] | None = None,
        registry_override: AgentRegistry | None = None,
    ) -> AgentSelectionResult:
        reg = registry_override or self.registry
        req_caps = [c.strip().lower().replace(" ", "_") for c in task.required_capabilities if c.strip()]

        # 1. If a specific agent was requested (e.g., from LLM or human edit), verify capability, availability, permissions
        if preferred_agent_id:
            candidate = reg.get_agent(preferred_agent_id)
            if candidate:
                if candidate.availability != AgentAvailability.active:
                    inactive_reason = (
                        f"Requested agent '{candidate.agent_name}' is currently '{candidate.availability.value}'. "
                    )
                else:
                    perm_ok = not required_permissions or set(required_permissions).issubset(set(candidate.permissions))
                    cap_overlap = set(req_caps) & set(candidate.capabilities)
                    type_ok = task.task_type in set(candidate.supported_task_types)
                    if perm_ok and (cap_overlap or type_ok or not req_caps):
                        missing = sorted(set(req_caps) - set(candidate.capabilities))
                        return AgentSelectionResult(
                            selected_agent_id=candidate.agent_id,
                            selected_agent_name=candidate.agent_name,
                            explanation=(
                                f"Selected '{candidate.agent_name}' via capability match "
                                f"({', '.join(sorted(cap_overlap)) or task.task_type}) and active status."
                            ),
                            missing_capabilities=missing,
                            human_intervention_required=False,
                        )
                    inactive_reason = (
                        f"Requested agent '{candidate.agent_name}' lacks required capabilities/permissions. "
                    )
            else:
                inactive_reason = f"Requested agent '{preferred_agent_id}' is not registered. "
        else:
            inactive_reason = ""

        # 2. Search active agents dynamically by capabilities and task type
        matches = reg.find_matching_agents(
            required_capabilities=req_caps,
            task_type=task.task_type,
            required_permissions=required_permissions,
            active_only=True,
        )
        if matches:
            best_agent, score, missing = matches[0]
            matched_caps = sorted(set(req_caps) & set(best_agent.capabilities))
            return AgentSelectionResult(
                selected_agent_id=best_agent.agent_id,
                selected_agent_name=best_agent.agent_name,
                explanation=(
                    f"{inactive_reason}Selected '{best_agent.agent_name}' (score={score}) "
                    f"matching capabilities [{', '.join(matched_caps) or task.task_type}]."
                ).strip(),
                missing_capabilities=missing,
                human_intervention_required=False,
            )

        # 3. Check if an inactive/busy agent would have matched, to give a precise explanation
        all_matches = reg.find_matching_agents(
            required_capabilities=req_caps,
            task_type=task.task_type,
            required_permissions=required_permissions,
            active_only=False,
        )
        if all_matches:
            unavailable_agent: AgentDefinition = all_matches[0][0]
            missing = all_matches[0][2]
            return AgentSelectionResult(
                selected_agent_id=None,
                selected_agent_name=None,
                explanation=(
                    f"No active agent available: matching agent '{unavailable_agent.agent_name}' "
                    f"is '{unavailable_agent.availability.value}'. Human intervention required."
                ),
                missing_capabilities=missing,
                human_intervention_required=True,
            )

        # 4. No agent has the required capabilities -> leave unassigned & request human intervention
        missing_caps = reg.identify_missing_capabilities(req_caps)
        if not missing_caps and req_caps:
            missing_caps = req_caps
        return AgentSelectionResult(
            selected_agent_id=None,
            selected_agent_name=None,
            explanation=(
                f"No registered agent satisfies required capabilities [{', '.join(missing_caps or req_caps or [task.task_type])}]. "
                "Task left unassigned; human intervention required."
            ),
            missing_capabilities=missing_caps or req_caps,
            human_intervention_required=True,
        )


agent_selector = AgentSelector()
