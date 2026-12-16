from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class RiskClassification(str, Enum):
    READ_ONLY = "READ_ONLY"
    COMPUTE_ONLY = "COMPUTE_ONLY"
    FILE_WRITE = "FILE_WRITE"
    EXTERNAL_SIDE_EFFECT = "EXTERNAL_SIDE_EFFECT"
    SENSITIVE_OPERATION = "SENSITIVE_OPERATION"


class ActionStatus(str, Enum):
    REQUESTED = "REQUESTED"
    VALIDATING = "VALIDATING"
    AUTHORIZATION_CHECK = "AUTHORIZATION_CHECK"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    READY = "READY"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"
    UNKNOWN_OUTCOME = "UNKNOWN_OUTCOME"


class IntegrationCreateRequest(BaseModel):
    provider: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=2, max_length=120)
    category: str = Field(default="Custom APIs", max_length=64)
    description: str = Field(default="", max_length=1000)
    auth_type: str = Field(default="api_key", max_length=40)
    config: dict[str, Any] = Field(default_factory=dict)


class IntegrationConnectRequest(BaseModel):
    credential_secret: str = Field(default="", max_length=2000)
    config_overrides: dict[str, Any] = Field(default_factory=dict)


class IntegrationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    integration_id: str
    provider: str
    display_name: str
    category: str
    description: str
    version: str
    auth_type: str
    connection_status: str
    health_status: str
    enabled: bool
    masked_credential: str | None = None
    created_at: datetime
    updated_at: datetime


class ExternalActionRequest(BaseModel):
    integration_id: str
    operation_id: str
    agent_id: str
    execution_id: str | None = None
    task_id: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = None


class ExternalActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    action_id: str
    idempotency_key: str
    integration_id: str
    operation_id: str
    agent_id: str
    execution_id: str | None = None
    task_id: str | None = None
    risk_level: RiskClassification
    status: ActionStatus
    external_resource_id: str | None = None
    result: dict[str, Any] | None = None
    error_message: str | None = None
    approval_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ActionApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    approval_id: str
    action_id: str
    agent_id: str
    integration_id: str
    operation_id: str
    risk_level: str
    reason: str
    status: str
    reviewer: str | None = None
    decision_comment: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


class ApprovalDecisionInput(BaseModel):
    reviewer: str = Field(default="Human Reviewer", min_length=1, max_length=100)
    comment: str = Field(default="", max_length=1000)


class WebhookCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    target_url: str = Field(min_length=8, max_length=500)
    secret: str = Field(min_length=8, max_length=256)
    events: list[str] = Field(default_factory=lambda: ["action.succeeded"])
