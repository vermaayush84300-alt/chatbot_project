import json

from sqlalchemy import select

from app.evidence.evidence_models import EvidenceRecord
from app.evidence.evidence_service import evidence_service


def test_evidence_contract_persists_versioned_references_and_redacts_secrets(test_db_session):
    db, _ = test_db_session
    event = evidence_service.record(
        db,
        module_id="module_1",
        component_id="planning_engine",
        operation_type="plan_generation",
        event_type="plan.created",
        actual_outcome="created",
        input_reference="request:req-123",
        output_reference="plan:plan-123",
        metadata={"task_count": 2, "api_key": "do-not-store", "safe_note": "token=hidden"},
        dedupe_key="test-plan-created-1",
    )
    db.commit()

    stored = db.scalar(select(EvidenceRecord).where(EvidenceRecord.evidence_id == event.evidence_id))
    payload = json.loads(stored.metadata_json)
    assert payload["contract_version"] == "1.0"
    assert payload["input_reference"] == "request:req-123"
    assert payload["metadata"]["api_key"] == "[REDACTED]"
    assert "hidden" not in payload["metadata"]["safe_note"]


def test_evidence_deduplicates_idempotent_event(test_db_session):
    db, _ = test_db_session
    values = dict(
        module_id="module_2",
        component_id="execution_event_manager",
        operation_type="execution_lifecycle",
        event_type="task.completed",
        actual_outcome="task.completed",
        dedupe_key="event-id-123",
    )
    first = evidence_service.record(db, **values)
    db.commit()
    second = evidence_service.record(db, **values)

    assert first.evidence_id == second.evidence_id
    assert db.scalar(select(EvidenceRecord).where(EvidenceRecord.evidence_id == first.evidence_id)) is not None


def test_module_five_evidence_endpoint_returns_live_module_inventory(client, test_db_session):
    db, _ = test_db_session
    evidence_service.record(
        db,
        module_id="module_4",
        component_id="integration_executor",
        operation_type="external_action",
        event_type="integration.action_finished",
        actual_outcome="succeeded",
        dedupe_key="integration-test-event-1",
    )
    db.commit()

    response = client.get("/api/v1/evaluations/evidence")
    assert response.status_code == 200
    body = response.json()
    assert body["contract_version"] == "1.0"
    assert body["total_events"] == 1
    assert body["modules"][-1] == {"module_id": "module_4", "event_count": 1, "component_count": 1}
    assert body["recent"][0]["event_type"] == "integration.action_finished"
