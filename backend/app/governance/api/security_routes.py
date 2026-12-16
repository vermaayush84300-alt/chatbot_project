from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.governance.models.security_models import Organization, SecurityAuditLog, SecurityIncident
from app.governance.services.security_service import security_service

router = APIRouter(tags=["Module 6 - Governance & Security"])


class RegisterInput(BaseModel):
    email: str = Field(min_length=5, max_length=200)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class LoginInput(BaseModel):
    email: str
    password: str


class OrgCreateInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class PolicyEvalInput(BaseModel):
    action: str
    resource: str
    org_id: str | None = None


bearer_scheme = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer access token required.", headers={"WWW-Authenticate": "Bearer"})
    user = security_service.verify_token(db, credentials.credentials)
    if user is None:
        raise HTTPException(status_code=401, detail="Session is invalid or expired.", headers={"WWW-Authenticate": "Bearer"})
    return user


def security_admin(user=Depends(current_user)):
    if user.role not in {"SUPER_ADMIN", "ORGANIZATION_ADMIN"}:
        raise HTTPException(status_code=403, detail="Security administrator role required.")
    return user


@router.post("/api/v1/auth/register", status_code=201)
def register(payload: RegisterInput, db: Session = Depends(get_db)):
    try:
        u = security_service.register_user(db, payload.email, payload.full_name, payload.password)
        return {"user_id": u.user_id, "email": u.email, "role": u.role}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/api/v1/auth/login")
def login(payload: LoginInput, db: Session = Depends(get_db)):
    try:
        u, token = security_service.login(db, payload.email, payload.password)
        return {"user_id": u.user_id, "email": u.email, "role": u.role, "access_token": token}
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.post("/api/v1/auth/logout")
def logout(user=Depends(current_user), credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme), db: Session = Depends(get_db)):
    ok = security_service.revoke_token(db, credentials.credentials)
    return {"revoked": ok}


@router.post("/api/v1/orgs", status_code=201)
def create_org(payload: OrgCreateInput, user=Depends(current_user), db: Session = Depends(get_db)):
    org = security_service.create_organization(db, payload.name, user.user_id)
    return {"org_id": org.org_id, "name": org.name}


@router.get("/api/v1/orgs/{org_id}/verify-member")
def verify_org_member(org_id: str, user=Depends(current_user), db: Session = Depends(get_db)):
    if not security_service.check_tenant_access(db, org_id, user.user_id):
        raise HTTPException(status_code=403, detail="Cross-tenant access denied.")
    return {"org_id": org_id, "user_id": user.user_id, "authorized": True}


@router.post("/api/v1/security/policy/evaluate")
def evaluate_policy(payload: PolicyEvalInput, user=Depends(current_user), db: Session = Depends(get_db)):
    decision, reason = security_service.evaluate_policy(
        db, user.email, user.role, payload.action, payload.resource, payload.org_id
    )
    return {"decision": decision, "reason": reason}


@router.get("/api/v1/security/incidents")
def list_incidents(db: Session = Depends(get_db), _user=Depends(security_admin)):
    rows = db.scalars(select(SecurityIncident).order_by(SecurityIncident.created_at.desc()).limit(50)).all()
    return [
        {
            "incident_id": r.incident_id,
            "event_type": r.event_type,
            "severity": r.severity,
            "affected_resource": r.affected_resource,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/api/v1/security/audit")
def list_security_audit(db: Session = Depends(get_db), _user=Depends(security_admin)):
    rows = db.scalars(select(SecurityAuditLog).order_by(SecurityAuditLog.created_at.desc()).limit(50)).all()
    return [
        {
            "id": r.id,
            "actor": r.actor,
            "role": r.role,
            "action": r.action,
            "resource": r.resource,
            "decision": r.decision,
            "reason": r.reason,
            "created_at": r.created_at,
        }
        for r in rows
    ]
