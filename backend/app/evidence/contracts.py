"""Backward-compatible shared evidence contract for Modules 1–4."""

from datetime import datetime, timezone
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_SENSITIVE_PARTS = ("password", "secret", "token", "api_key", "authorization", "private_key", "reasoning")
_SECRET_VALUE = re.compile(r"(?i)(api[_ -]?key|access[_ -]?token|refresh[_ -]?token|token|password|secret|authorization)\s*[:=]\s*\S+|Bearer\s+[A-Za-z0-9._~+/-]+")


def _safe_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): ("[REDACTED]" if any(part in str(key).lower() for part in _SENSITIVE_PARTS) else _safe_value(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_safe_value(item) for item in value]
    if isinstance(value, str):
        return _SECRET_VALUE.sub("[REDACTED]", value[:1000])
    return value


class EvidenceContract(BaseModel):
    """Versioned event envelope. Large inputs and outputs are represented by references."""

    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["1.0"] = "1.0"
    module_id: Literal["module_1", "module_2", "module_3", "module_4"]
    component_id: str = Field(min_length=1, max_length=64)
    execution_id: str | None = Field(default=None, max_length=64)
    task_id: str | None = Field(default=None, max_length=64)
    agent_id: str | None = Field(default=None, max_length=64)
    operation_type: str = Field(min_length=1, max_length=64)
    event_type: str = Field(min_length=1, max_length=64)
    input_reference: str | None = Field(default=None, max_length=255)
    output_reference: str | None = Field(default=None, max_length=255)
    expected_outcome: str | None = Field(default=None, max_length=500)
    actual_outcome: str = Field(default="", max_length=1000)
    validation_status: str = Field(default="valid", max_length=32)
    source_references: list[str] = Field(default_factory=list, max_length=100)
    error_category: str | None = Field(default=None, max_length=64)
    duration_ms: int | None = Field(default=None, ge=0)
    resource_usage: dict[str, Any] = Field(default_factory=dict)
    configuration_version: str | None = Field(default=None, max_length=80)
    dataset_version: str | None = Field(default=None, max_length=80)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: str = Field(min_length=1, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source_references", "resource_usage", "metadata", mode="before")
    @classmethod
    def redact_sensitive_fields(cls, value: Any) -> Any:
        return _safe_value(value)

    @field_validator("actual_outcome", "expected_outcome", "input_reference", "output_reference", mode="before")
    @classmethod
    def bound_and_redact_text(cls, value: Any) -> Any:
        if value is None or not isinstance(value, str):
            return value
        return _SECRET_VALUE.sub("[REDACTED]", value[:1000])
