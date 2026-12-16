import asyncio
import json
import uuid
from typing import Any
from sqlalchemy.orm import Session

from app.evidence.evidence_service import evidence_service
from app.execution.models.execution_models import ExecutionEvent


class EventManager:
    """Persists execution events in SQLite and fans them out to WebSocket subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue]] = {}

    def subscribe(self, execution_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subscribers.setdefault(execution_id, set()).add(q)
        return q

    def unsubscribe(self, execution_id: str, q: asyncio.Queue) -> None:
        subs = self._subscribers.get(execution_id)
        if subs:
            subs.discard(q)

    def publish(
        self,
        db: Session,
        execution_id: str,
        event_type: str,
        message: str,
        task_execution_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> ExecutionEvent:
        evt = ExecutionEvent(
            event_id=f"evt_{uuid.uuid4().hex[:10]}",
            execution_id=execution_id,
            task_execution_id=task_execution_id,
            event_type=event_type,
            message=message,
            payload_json=json.dumps(payload or {}),
        )
        db.add(evt)
        evidence_service.record(
            db,
            module_id="module_2",
            component_id="execution_event_manager",
            operation_type="execution_lifecycle",
            event_type=event_type,
            actual_outcome=event_type,
            validation_status="failed" if event_type.endswith(".failed") else "recorded",
            execution_id=execution_id,
            task_id=task_execution_id,
            input_reference=f"execution-event:{evt.event_id}",
            metadata={"message_reference": event_type},
            dedupe_key=f"execution-event:{evt.event_id}",
        )
        db.flush()

        event_dict = {
            "event_id": evt.event_id,
            "execution_id": evt.execution_id,
            "task_execution_id": evt.task_execution_id,
            "event_type": evt.event_type,
            "message": evt.message,
            "payload": payload or {},
        }
        for q in list(self._subscribers.get(execution_id, set())):
            try:
                q.put_nowait(event_dict)
            except asyncio.QueueFull:
                pass
        return evt


event_manager = EventManager()
