from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class FeedbackCreateRequest(BaseModel):
    execution_id: str | None = None
    task_id: str | None = None
    agent_id: str | None = None
    provider: str = Field(default="human_reviewer", max_length=64)
    rating: int = Field(ge=1, le=5)
    category: str = Field(default="quality", max_length=64)
    comment: str = Field(min_length=2, max_length=2000)


class BenchmarkCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    category: str = Field(default="research_and_retrieval", max_length=80)
    instruction: str = Field(min_length=5, max_length=2000)
    expected_agents: list[str] = Field(default_factory=list)
    difficulty: str = Field(default="medium", max_length=24)


class PromptVersionCreateRequest(BaseModel):
    agent_id: str
    version_label: str = Field(min_length=1, max_length=40)
    template: str = Field(min_length=5, max_length=4000)
    task_category: str = Field(default="general", max_length=80)


class ExperimentCreateRequest(BaseModel):
    hypothesis: str = Field(min_length=5, max_length=1000)
    objective: str = Field(min_length=5, max_length=1000)
    baseline_config: dict[str, Any] = Field(default_factory=dict)
    candidate_config: dict[str, Any] = Field(default_factory=dict)
    benchmark_id: str | None = None


class RecommendationCreateRequest(BaseModel):
    target_component: str
    current_config: dict[str, Any] = Field(default_factory=dict)
    proposed_config: dict[str, Any] = Field(default_factory=dict)
    problem: str
    expected_benefit: str
    risk_notes: str = "Low"
    rollback_plan: str = "Restore previous snapshot"


class ApprovalDecision(BaseModel):
    reviewer: str = Field(default="Human Reviewer", min_length=1, max_length=100)
    comment: str = Field(default="", max_length=1000)
