from app.schemas.planning import ExtractedGoal, ParsedInstruction


class GoalExtractor:
    """Transforms parsed instruction metadata into a normalized planning goal specification."""

    def extract(self, parsed: ParsedInstruction) -> ExtractedGoal:
        success_criteria = [
            f"Address requirement: {req}" for req in parsed.requirements[:6]
        ] or [f"Satisfy user objective: {parsed.main_goal}"]

        if parsed.constraints:
            success_criteria.append(f"Respect constraints: {'; '.join(parsed.constraints)}")

        key_entities = {
            "competitor_count": parsed.number_of_competitors,
            "deadline": parsed.deadline,
            "priority": parsed.priority.value,
            "complexity": parsed.complexity,
        }

        return ExtractedGoal(
            main_goal=parsed.main_goal,
            domain=parsed.domain,
            success_criteria=success_criteria,
            deliverables=parsed.requested_deliverables,
            key_entities={k: v for k, v in key_entities.items() if v is not None},
        )


goal_extractor = GoalExtractor()
