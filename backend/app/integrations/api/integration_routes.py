from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.chief_of_staff import verify_write_access
from app.database.db import get_db
from app.integrations.models.integration_models import (
    ActionApproval,
    ExternalAction,
    IntegrationAuditLog,
    WebhookEndpoint,
)
from app.integrations.schemas.integration import (
    ActionApprovalOut,
    ApprovalDecisionInput,
    ExternalActionOut,
    ExternalActionRequest,
    IntegrationConnectRequest,
    IntegrationCreateRequest,
    IntegrationOut,
    WebhookCreateRequest,
)
from app.integrations.services.integration_service import integration_service

router = APIRouter(tags=["Module 4 - Integrations & External Actions"])


@router.get("/api/v1/integrations", response_model=list[IntegrationOut])
def list_integrations(db: Session = Depends(get_db)) -> list[IntegrationOut]:
    return integration_service.list_integrations(db)


@router.post("/api/v1/integrations", response_model=IntegrationOut, status_code=201, dependencies=[Depends(verify_write_access)])
def create_integration(payload: IntegrationCreateRequest, db: Session = Depends(get_db)) -> IntegrationOut:
    return integration_service.create_integration(db, payload)


@router.post("/api/v1/integrations/{integration_id}/connect", response_model=IntegrationOut, dependencies=[Depends(verify_write_access)])
def connect_integration(
    integration_id: str, payload: IntegrationConnectRequest, db: Session = Depends(get_db)
) -> IntegrationOut:
    try:
        return integration_service.connect(db, integration_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/integrations/{integration_id}/disconnect", response_model=IntegrationOut, dependencies=[Depends(verify_write_access)])
def disconnect_integration(integration_id: str, db: Session = Depends(get_db)) -> IntegrationOut:
    try:
        return integration_service.disconnect(db, integration_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/v1/integrations/{integration_id}/operations")
def list_integration_operations(integration_id: str, db: Session = Depends(get_db)):
    try:
        ops = integration_service.list_operations(db, integration_id)
        return [
            {
                "operation_id": o.operation_id,
                "name": o.name,
                "description": o.description,
                "risk_level": o.risk_level.value,
                "requires_approval": o.requires_approval,
                "allowed_agents": list(o.allowed_agents),
            }
            for o in ops
        ]
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/actions", response_model=ExternalActionOut, status_code=201, dependencies=[Depends(verify_write_access)])
def create_external_action(payload: ExternalActionRequest, db: Session = Depends(get_db)) -> ExternalActionOut:
    try:
        return integration_service.request_action(db, payload)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/v1/actions", response_model=list[ExternalActionOut])
def list_external_actions(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.scalars(select(ExternalAction).order_by(ExternalAction.created_at.desc()).limit(limit)).all()
    return [integration_service._action_to_out(r) for r in rows]


@router.get("/api/v1/approvals", response_model=list[ActionApprovalOut])
def list_action_approvals(db: Session = Depends(get_db)):
    rows = db.scalars(select(ActionApproval).order_by(ActionApproval.created_at.desc())).all()
    return rows


@router.post("/api/v1/approvals/{approval_id}/approve", response_model=ExternalActionOut, dependencies=[Depends(verify_write_access)])
def approve_external_action(
    approval_id: str, payload: ApprovalDecisionInput | None = None, db: Session = Depends(get_db)
) -> ExternalActionOut:
    try:
        return integration_service.approve_and_execute(db, approval_id, payload or ApprovalDecisionInput())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/api/v1/approvals/{approval_id}/reject", response_model=ExternalActionOut, dependencies=[Depends(verify_write_access)])
def reject_external_action(
    approval_id: str, payload: ApprovalDecisionInput, db: Session = Depends(get_db)
) -> ExternalActionOut:
    try:
        return integration_service.reject_approval(db, approval_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/webhooks", status_code=201, dependencies=[Depends(verify_write_access)])
def register_webhook(payload: WebhookCreateRequest, db: Session = Depends(get_db)):
    try:
        wh = integration_service.register_webhook(db, payload)
        return {"webhook_id": wh.webhook_id, "name": wh.name, "target_url": wh.target_url, "enabled": wh.enabled}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/v1/webhooks")
def list_webhooks(db: Session = Depends(get_db)):
    rows = db.scalars(select(WebhookEndpoint).order_by(WebhookEndpoint.created_at.desc())).all()
    return [
        {"webhook_id": w.webhook_id, "name": w.name, "target_url": w.target_url, "enabled": w.enabled}
        for w in rows
    ]


@router.get("/api/v1/integration-audit")
def list_integration_audit(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.scalars(select(IntegrationAuditLog).order_by(IntegrationAuditLog.created_at.desc()).limit(limit)).all()
    return [
        {
            "id": r.id,
            "action_id": r.action_id,
            "agent_id": r.agent_id,
            "integration_id": r.integration_id,
            "operation_id": r.operation_id,
            "allowed": r.allowed,
            "detail": r.detail,
            "created_at": r.created_at,
        }
        for r in rows
    ]
