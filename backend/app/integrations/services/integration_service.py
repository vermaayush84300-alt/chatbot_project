import base64
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.connectors.base_connector import OperationSpec, validate_external_url
from app.integrations.connectors.providers import CONNECTOR_MAP
from app.evidence.evidence_service import evidence_service
from app.integrations.models.integration_models import (
    ActionApproval,
    ExternalAction,
    IntegrationAuditLog,
    IntegrationCredential,
    IntegrationInstance,
    WebhookEndpoint,
)
from app.integrations.schemas.integration import (
    ActionStatus,
    ApprovalDecisionInput,
    ExternalActionOut,
    ExternalActionRequest,
    IntegrationConnectRequest,
    IntegrationCreateRequest,
    IntegrationOut,
    RiskClassification,
    WebhookCreateRequest,
)


def mask_secret(secret: str) -> str:
    if not secret:
        return "none"
    if len(secret) <= 4:
        return "****"
    return f"***{secret[-4:]}"


def _encode_dev_secret(secret: str) -> str:
    return base64.b64encode(secret.encode("utf-8")).decode("ascii")


def _decode_dev_secret(encoded: str) -> str:
    if not encoded:
        return ""
    return base64.b64decode(encoded.encode("ascii")).decode("utf-8")


DEFAULT_INTEGRATIONS = [
    ("int_github", "github", "GitHub", "Development", "Repositories, issues, and PRs."),
    ("int_google", "google_workspace", "Google Workspace", "Productivity", "Drive, Docs, Sheets, Gmail, Calendar."),
    ("int_slack", "slack", "Slack", "Communication", "Channel messaging and notifications."),
    ("int_notion", "notion", "Notion", "Productivity", "Pages and databases."),
    ("int_sqlite", "sqlite_readonly", "SQLite Read-Only", "Databases", "Parameterized read-only SQL queries."),
    ("int_rest", "custom_rest", "Custom REST API", "Custom APIs", "SSRF-protected custom REST connector."),
]


class IntegrationService:
    """Manages Integration Registry, Credential Vault, Permissions, Approvals, and External Actions."""

    def seed_defaults(self, db: Session) -> None:
        existing = set(db.scalars(select(IntegrationInstance.integration_id)).all())
        added = False
        for iid, prov, name, cat, desc in DEFAULT_INTEGRATIONS:
            if iid in existing:
                continue
            status = "connected" if prov == "sqlite_readonly" else "disconnected"
            health = "healthy" if prov == "sqlite_readonly" else "unknown"
            db.add(
                IntegrationInstance(
                    integration_id=iid,
                    provider=prov,
                    display_name=name,
                    category=cat,
                    description=desc,
                    connection_status=status,
                    health_status=health,
                )
            )
            added = True
        if added:
            db.commit()

    def _to_out(self, db: Session, inst: IntegrationInstance) -> IntegrationOut:
        cred = db.scalar(
            select(IntegrationCredential).where(IntegrationCredential.integration_id == inst.integration_id)
        )
        return IntegrationOut(
            integration_id=inst.integration_id,
            provider=inst.provider,
            display_name=inst.display_name,
            category=inst.category,
            description=inst.description,
            version=inst.version,
            auth_type=inst.auth_type,
            connection_status=inst.connection_status,
            health_status=inst.health_status,
            enabled=inst.enabled,
            masked_credential=cred.masked_hint if cred else None,
            created_at=inst.created_at,
            updated_at=inst.updated_at,
        )

    def list_integrations(self, db: Session) -> list[IntegrationOut]:
        self.seed_defaults(db)
        rows = db.scalars(select(IntegrationInstance).order_by(IntegrationInstance.display_name)).all()
        return [self._to_out(db, r) for r in rows]

    def create_integration(self, db: Session, payload: IntegrationCreateRequest) -> IntegrationOut:
        self.seed_defaults(db)
        inst = IntegrationInstance(
            integration_id=f"int_{uuid.uuid4().hex[:8]}",
            provider=payload.provider,
            display_name=payload.display_name,
            category=payload.category,
            description=payload.description,
            auth_type=payload.auth_type,
            config_json=json.dumps(payload.config),
        )
        db.add(inst)
        db.commit()
        db.refresh(inst)
        return self._to_out(db, inst)

    def connect(self, db: Session, integration_id: str, payload: IntegrationConnectRequest) -> IntegrationOut:
        inst = db.get(IntegrationInstance, integration_id)
        if not inst:
            raise KeyError("Integration not found.")
        cfg = json.loads(inst.config_json or "{}")
        cfg.update(payload.config_overrides)
        inst.config_json = json.dumps(cfg)

        if payload.credential_secret:
            cred = db.scalar(
                select(IntegrationCredential).where(IntegrationCredential.integration_id == integration_id)
            )
            if cred:
                cred.masked_hint = mask_secret(payload.credential_secret)
                cred.encoded_secret = _encode_dev_secret(payload.credential_secret)
            else:
                db.add(
                    IntegrationCredential(
                        credential_id=f"cred_{uuid.uuid4().hex[:8]}",
                        integration_id=integration_id,
                        masked_hint=mask_secret(payload.credential_secret),
                        encoded_secret=_encode_dev_secret(payload.credential_secret),
                    )
                )

        connector = CONNECTOR_MAP.get(inst.provider)
        ok, msg = connector.health_check(cfg, payload.credential_secret) if connector else (False, "Unknown provider")
        inst.connection_status = "connected" if ok else "error"
        inst.health_status = "healthy" if ok else f"unhealthy: {msg}"
        db.commit()
        db.refresh(inst)
        return self._to_out(db, inst)

    def disconnect(self, db: Session, integration_id: str) -> IntegrationOut:
        inst = db.get(IntegrationInstance, integration_id)
        if not inst:
            raise KeyError("Integration not found.")
        cred = db.scalar(select(IntegrationCredential).where(IntegrationCredential.integration_id == integration_id))
        if cred:
            db.delete(cred)
        inst.connection_status = "disconnected"
        inst.health_status = "unknown"
        db.commit()
        db.refresh(inst)
        return self._to_out(db, inst)

    def list_operations(self, db: Session, integration_id: str) -> list[OperationSpec]:
        inst = db.get(IntegrationInstance, integration_id)
        if not inst:
            raise KeyError("Integration not found.")
        connector = CONNECTOR_MAP.get(inst.provider)
        return connector.list_operations() if connector else []

    def request_action(self, db: Session, req: ExternalActionRequest) -> ExternalActionOut:
        self.seed_defaults(db)
        idem = req.idempotency_key or f"idem_{uuid.uuid4().hex[:12]}"
        existing = db.scalar(select(ExternalAction).where(ExternalAction.idempotency_key == idem))
        if existing:
            return self._action_to_out(existing)

        inst = db.get(IntegrationInstance, req.integration_id)
        if not inst or not inst.enabled:
            raise ValueError(f"Integration '{req.integration_id}' is unavailable or disabled.")

        connector = CONNECTOR_MAP.get(inst.provider)
        if not connector:
            raise ValueError(f"No connector registered for provider '{inst.provider}'.")

        op = next((o for o in connector.list_operations() if o.operation_id == req.operation_id), None)
        if not op:
            raise ValueError(f"Operation '{req.operation_id}' not found on '{inst.provider}'.")

        # Deterministic permission check
        if op.allowed_agents and req.agent_id not in op.allowed_agents:
            db.add(
                IntegrationAuditLog(
                    agent_id=req.agent_id,
                    integration_id=req.integration_id,
                    operation_id=req.operation_id,
                    allowed=False,
                    detail=f"Permission denied: agent '{req.agent_id}' not in {op.allowed_agents}.",
                )
            )
            evidence_service.record(
                db,
                module_id="module_4",
                component_id="integration_authorization",
                operation_type="integration_permission_check",
                event_type="integration.permission_denied",
                actual_outcome="denied",
                validation_status="failed",
                execution_id=req.execution_id,
                task_id=req.task_id,
                agent_id=req.agent_id,
                error_category="permission_denied",
                input_reference=f"integration:{req.integration_id}/operation:{req.operation_id}",
                metadata={"integration_id": req.integration_id, "operation_id": req.operation_id},
            )
            db.commit()
            raise PermissionError(f"Agent '{req.agent_id}' is not authorized to invoke '{req.operation_id}'.")

        params_hash = hashlib.sha256(json.dumps(req.params, sort_keys=True).encode("utf-8")).hexdigest()
        action = ExternalAction(
            action_id=f"act_{uuid.uuid4().hex[:10]}",
            idempotency_key=idem,
            integration_id=req.integration_id,
            operation_id=req.operation_id,
            agent_id=req.agent_id,
            execution_id=req.execution_id,
            task_id=req.task_id,
            params_json=json.dumps(req.params),
            params_hash=params_hash,
            risk_level=op.risk_level.value,
            status=ActionStatus.AUTHORIZATION_CHECK.value,
        )
        db.add(action)
        db.flush()

        if op.requires_approval or op.risk_level in {
            RiskClassification.EXTERNAL_SIDE_EFFECT,
            RiskClassification.SENSITIVE_OPERATION,
        }:
            approval = ActionApproval(
                approval_id=f"appr_{uuid.uuid4().hex[:10]}",
                action_id=action.action_id,
                agent_id=req.agent_id,
                integration_id=req.integration_id,
                operation_id=req.operation_id,
                params_hash=params_hash,
                risk_level=op.risk_level.value,
                reason=f"Operation '{op.name}' requires human approval ({op.risk_level.value}).",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
            )
            db.add(approval)
            action.approval_id = approval.approval_id
            action.status = ActionStatus.APPROVAL_PENDING.value
            db.add(
                IntegrationAuditLog(
                    action_id=action.action_id,
                    agent_id=req.agent_id,
                    integration_id=req.integration_id,
                    operation_id=req.operation_id,
                    allowed=True,
                    detail="Queued for human approval.",
                )
            )
            evidence_service.record(
                db,
                module_id="module_4",
                component_id="integration_approval",
                operation_type="external_action_request",
                event_type="integration.approval_required",
                actual_outcome="pending_approval",
                validation_status="pending",
                execution_id=req.execution_id,
                task_id=req.task_id,
                agent_id=req.agent_id,
                input_reference=f"action:{action.action_id}",
                output_reference=f"approval:{approval.approval_id}",
                metadata={"operation_id": req.operation_id, "risk_level": op.risk_level.value, "params_digest": params_hash},
                dedupe_key=f"integration-action:{action.action_id}:approval-required",
            )
            db.commit()
            db.refresh(action)
            return self._action_to_out(action)

        # Execute immediately for authorized READ_ONLY / non-approval ops
        return self._execute_action(db, action, inst, connector)

    def approve_and_execute(
        self, db: Session, approval_id: str, decision: ApprovalDecisionInput
    ) -> ExternalActionOut:
        approval = db.get(ActionApproval, approval_id)
        if not approval:
            raise KeyError("Approval request not found.")
        if approval.status != "PENDING":
            raise ValueError(f"Approval is already '{approval.status}'.")
        if approval.expires_at:
            exp = approval.expires_at if approval.expires_at.tzinfo else approval.expires_at.replace(tzinfo=timezone.utc)
            if exp <= datetime.now(timezone.utc):
                approval.status = "EXPIRED"
                db.commit()
                raise ValueError("Approval has expired.")

        action = db.get(ExternalAction, approval.action_id)
        if not action or action.params_hash != approval.params_hash:
            raise ValueError("Action parameters changed after approval request.")

        approval.status = "APPROVED"
        approval.reviewer = decision.reviewer
        approval.decision_comment = decision.comment
        approval.decided_at = datetime.now(timezone.utc)

        inst = db.get(IntegrationInstance, action.integration_id)
        connector = CONNECTOR_MAP.get(inst.provider) if inst else None
        if not inst or not connector:
            raise ValueError("Integration connector unavailable.")

        return self._execute_action(db, action, inst, connector)

    def reject_approval(self, db: Session, approval_id: str, decision: ApprovalDecisionInput) -> ExternalActionOut:
        approval = db.get(ActionApproval, approval_id)
        if not approval:
            raise KeyError("Approval request not found.")
        approval.status = "REJECTED"
        approval.reviewer = decision.reviewer
        approval.decision_comment = decision.comment
        approval.decided_at = datetime.now(timezone.utc)

        action = db.get(ExternalAction, approval.action_id)
        if action:
            action.status = ActionStatus.CANCELLED.value
            action.error_message = f"Rejected by {decision.reviewer}: {decision.comment}"
        db.commit()
        return self._action_to_out(action)  # type: ignore[arg-type]

    def _execute_action(self, db: Session, action: ExternalAction, inst: IntegrationInstance, connector) -> ExternalActionOut:
        action.status = ActionStatus.EXECUTING.value
        cred = db.scalar(
            select(IntegrationCredential).where(IntegrationCredential.integration_id == inst.integration_id)
        )
        secret = _decode_dev_secret(cred.encoded_secret) if cred else ""
        cfg = json.loads(inst.config_json or "{}")
        params = json.loads(action.params_json or "{}")

        res = connector.execute(action.operation_id, params, cfg, secret)
        if res.success:
            action.status = ActionStatus.SUCCEEDED.value
            action.external_resource_id = res.external_resource_id
            action.result_json = json.dumps(res.data)
            action.error_message = None
        elif res.unknown_outcome:
            action.status = ActionStatus.UNKNOWN_OUTCOME.value
            action.error_message = res.error
        else:
            action.status = ActionStatus.FAILED.value
            action.error_message = res.error

        db.add(
            IntegrationAuditLog(
                action_id=action.action_id,
                agent_id=action.agent_id,
                integration_id=action.integration_id,
                operation_id=action.operation_id,
                allowed=True,
                detail=f"Executed with status {action.status}",
            )
        )
        evidence_service.record(
            db,
            module_id="module_4",
            component_id="integration_executor",
            operation_type="external_action",
            event_type="integration.action_finished",
            actual_outcome=action.status,
            validation_status="passed" if action.status == ActionStatus.SUCCEEDED.value else "failed" if action.status == ActionStatus.FAILED.value else "unknown",
            execution_id=action.execution_id,
            task_id=action.task_id,
            agent_id=action.agent_id,
            error_category="connector_error" if action.status in {ActionStatus.FAILED.value, ActionStatus.UNKNOWN_OUTCOME.value} else None,
            input_reference=f"action:{action.action_id}",
            output_reference=action.external_resource_id,
            metadata={"integration_id": action.integration_id, "operation_id": action.operation_id, "risk_level": action.risk_level, "approval_reference": action.approval_id},
            dedupe_key=f"integration-action:{action.action_id}:finished",
        )
        db.commit()
        db.refresh(action)
        return self._action_to_out(action)

    def _action_to_out(self, a: ExternalAction) -> ExternalActionOut:
        return ExternalActionOut(
            action_id=a.action_id,
            idempotency_key=a.idempotency_key,
            integration_id=a.integration_id,
            operation_id=a.operation_id,
            agent_id=a.agent_id,
            execution_id=a.execution_id,
            task_id=a.task_id,
            risk_level=RiskClassification(a.risk_level),
            status=ActionStatus(a.status),
            external_resource_id=a.external_resource_id,
            result=json.loads(a.result_json) if a.result_json else None,
            error_message=a.error_message,
            approval_id=a.approval_id,
            created_at=a.created_at,
            updated_at=a.updated_at,
        )

    def register_webhook(self, db: Session, payload: WebhookCreateRequest) -> WebhookEndpoint:
        validate_external_url(payload.target_url)
        wh = WebhookEndpoint(
            webhook_id=f"wh_{uuid.uuid4().hex[:10]}",
            name=payload.name,
            target_url=payload.target_url,
            secret_hash=hashlib.sha256(payload.secret.encode("utf-8")).hexdigest(),
            events_json=json.dumps(payload.events),
        )
        db.add(wh)
        db.commit()
        db.refresh(wh)
        return wh

    @staticmethod
    def verify_webhook_signature(secret: str, payload_bytes: bytes, signature_hex: str) -> bool:
        expected = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature_hex)


integration_service = IntegrationService()
