from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class MemoryType(str, Enum):
    WORKING = "working"
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PROCEDURAL = "procedural"
    AGENT = "agent"
    ORGANIZATIONAL = "organizational"


class VisibilityScope(str, Enum):
    PRIVATE_USER = "PRIVATE_USER"
    PRIVATE_AGENT = "PRIVATE_AGENT"
    EXECUTION = "EXECUTION"
    PROJECT = "PROJECT"
    ORGANIZATION = "ORGANIZATION"


class VerificationStatus(str, Enum):
    PENDING_REVIEW = "pending_review"
    VERIFIED = "verified"
    REJECTED = "rejected"
    CONFLICTING = "conflicting"


class MemoryCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    content: str = Field(min_length=3, max_length=20000)
    memory_type: MemoryType = MemoryType.SEMANTIC
    category: str = Field(default="general", max_length=80)
    tags: list[str] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    visibility_scope: VisibilityScope = VisibilityScope.ORGANIZATION
    owner_agent_id: str | None = None
    owner_user_id: str | None = None
    execution_id: str | None = None
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)
    require_review: bool = False
    expires_at: datetime | None = None


class MemoryUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    content: str | None = Field(default=None, min_length=3, max_length=20000)
    category: str | None = None
    tags: list[str] | None = None
    source_references: list[str] | None = None
    change_note: str = Field(default="Updated memory record", max_length=500)


class MemoryRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    memory_id: str
    title: str
    content: str
    memory_type: MemoryType
    category: str
    tags: list[str] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    visibility_scope: VisibilityScope
    owner_agent_id: str | None = None
    owner_user_id: str | None = None
    execution_id: str | None = None
    confidence: float
    verification_status: VerificationStatus
    version: int
    is_archived: bool
    expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class MemorySearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    mode: str = Field(default="hybrid")  # keyword | semantic | hybrid
    memory_type: MemoryType | None = None
    category: str | None = None
    caller_agent_id: str | None = None
    caller_user_id: str | None = None
    execution_id: str | None = None
    verified_only: bool = False
    limit: int = Field(default=10, ge=1, le=50)


class RankedMemoryOut(BaseModel):
    memory: MemoryRecordOut
    score: float
    keyword_score: float
    semantic_score: float
    ranking_explanation: str


class KnowledgeEntityCreate(BaseModel):
    entity_type: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)
    source_references: list[str] = Field(default_factory=list)


class KnowledgeEntityOut(BaseModel):
    entity_id: str
    entity_type: str
    name: str
    description: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    source_references: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class KnowledgeRelationshipCreate(BaseModel):
    source_entity_id: str
    relationship_type: str = Field(min_length=2, max_length=80)
    target_entity_id: str
    evidence_ref: str = Field(default="", max_length=500)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class KnowledgeRelationshipOut(BaseModel):
    relationship_id: str
    source_entity_id: str
    relationship_type: str
    target_entity_id: str
    evidence_ref: str
    confidence: float
    created_at: datetime
