import hashlib
import json
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.evidence.contracts import EvidenceContract
from app.evidence.evidence_models import EvidenceRecord


class EvidenceService:
    """Validates and persists the shared, privacy-minimized evidence envelope."""

    def record(
        self,
        db: Session,
        module_id: str,
        component_id: str,
        operation_type: str,
        event_type: str,
        actual_outcome: str,
        validation_status: str = "valid",
        execution_id: str | None = None,
        task_id: str | None = None,
        agent_id: str | None = None,
        error_category: str | None = None,
        duration_ms: int | None = None,
        correlation_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        input_reference: str | None = None,
        output_reference: str | None = None,
        expected_outcome: str | None = None,
        source_references: list[str] | None = None,
        resource_usage: dict[str, Any] | None = None,
        configuration_version: str | None = None,
        dataset_version: str | None = None,
        dedupe_key: str | None = None,
    ) -> EvidenceRecord:
        correlation_id = correlation_id or f"corr_{uuid.uuid4().hex[:10]}"
        contract = EvidenceContract(
            module_id=module_id,
            component_id=component_id,
            execution_id=execution_id,
            task_id=task_id,
            agent_id=agent_id,
            operation_type=operation_type,
            event_type=event_type,
            input_reference=input_reference,
            output_reference=output_reference,
            expected_outcome=expected_outcome,
            actual_outcome=actual_outcome,
            validation_status=validation_status,
            source_references=source_references or [],
            error_category=error_category,
            duration_ms=duration_ms,
            resource_usage=resource_usage or {},
            configuration_version=configuration_version,
            dataset_version=dataset_version,
            correlation_id=correlation_id,
            metadata=metadata or {},
        )

        if dedupe_key:
            stable_id = hashlib.sha256(f"{module_id}:{dedupe_key}".encode("utf-8")).hexdigest()[:40]
            evidence_id = f"ev_{stable_id}"
            existing = db.get(EvidenceRecord, evidence_id)
            if existing:
                return existing
        else:
            evidence_id = f"ev_{uuid.uuid4().hex[:10]}"

        payload = contract.model_dump(mode="json", exclude={
            "module_id", "component_id", "execution_id", "task_id", "agent_id", "operation_type", "event_type",
            "actual_outcome", "validation_status", "error_category", "duration_ms", "correlation_id", "timestamp",
        })
        event = EvidenceRecord(
            evidence_id=evidence_id,
            module_id=contract.module_id,
            component_id=contract.component_id,
            execution_id=contract.execution_id,
            task_id=contract.task_id,
            agent_id=contract.agent_id,
            operation_type=contract.operation_type,
            event_type=contract.event_type,
            validation_status=contract.validation_status,
            actual_outcome=contract.actual_outcome,
            error_category=contract.error_category,
            duration_ms=contract.duration_ms,
            correlation_id=contract.correlation_id,
            metadata_json=json.dumps(payload),
            created_at=contract.timestamp,
        )
        db.add(event)
        # Flush inside the caller's transaction: evidence failure remains visible and
        # rolls back with its operation instead of being silently dropped.
        db.flush()
        return event

    def summary_by_module(self, db: Session) -> dict[str, int]:
        rows = db.execute(
            select(EvidenceRecord.module_id, func.count(EvidenceRecord.evidence_id)).group_by(EvidenceRecord.module_id)
        ).all()
        return {module: int(count) for module, count in rows}


evidence_service = EvidenceService()
