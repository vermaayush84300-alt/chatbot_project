import hashlib
import hmac
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.governance.models.security_models import (
    Organization,
    OrganizationMember,
    SecurityAuditLog,
    SecurityIncident,
    UserAccount,
    UserSession,
)

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "SUPER_ADMIN": {"*"},
    "ORGANIZATION_ADMIN": {"create", "read", "update", "delete", "execute", "approve", "deploy", "configure", "manage_credentials"},
    "PROJECT_MANAGER": {"create", "read", "update", "execute", "approve"},
    "DEVELOPER": {"create", "read", "update", "execute"},
    "ANALYST": {"create", "read", "execute"},
    "REVIEWER": {"read", "approve"},
    "USER": {"create", "read", "execute"},
    "READ_ONLY_USER": {"read"},
}


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${dk}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, dk = stored.split("$", 1)
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
        return hmac.compare_digest(candidate, dk)
    except Exception:
        return False


class SecurityService:
    """Module 6 Identity, Tenant Isolation, RBAC, Policy Engine, and Audit Service."""

    def register_user(self, db: Session, email: str, full_name: str, password: str) -> UserAccount:
        existing = db.scalar(select(UserAccount).where(UserAccount.email == email.lower().strip()))
        if existing:
            raise ValueError("Email already registered.")
        user = UserAccount(
            user_id=f"usr_{uuid.uuid4().hex[:10]}",
            email=email.lower().strip(),
            full_name=full_name.strip(),
            password_hash=hash_password(password),
            # Public self-registration must never grant a caller-selected role.
            role="USER",
        )
        db.add(user)
        db.add(SecurityAuditLog(actor=user.email, role=user.role, action="register", resource="user_account", decision="ALLOW", reason="User registered"))
        db.commit()
        db.refresh(user)
        return user

    def login(self, db: Session, email: str, password: str) -> tuple[UserAccount, str]:
        user = db.scalar(select(UserAccount).where(UserAccount.email == email.lower().strip()))
        if not user or not user.is_active or not verify_password(password, user.password_hash):
            db.add(SecurityAuditLog(actor=email, role="ANONYMOUS", action="login", resource="session", decision="DENY", reason="Invalid credentials"))
            db.commit()
            raise PermissionError("Invalid email or password.")
        raw_token = secrets.token_urlsafe(32)
        tok_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        sess = UserSession(
            session_id=f"sess_{uuid.uuid4().hex[:10]}",
            user_id=user.user_id,
            token_hash=tok_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=12),
        )
        db.add(sess)
        db.add(SecurityAuditLog(actor=user.email, role=user.role, action="login", resource="session", decision="ALLOW", reason="Session issued"))
        db.commit()
        return user, raw_token

    def verify_token(self, db: Session, raw_token: str) -> UserAccount | None:
        tok_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        sess = db.scalar(select(UserSession).where(UserSession.token_hash == tok_hash, UserSession.revoked.is_(False)))
        if not sess:
            return None
        exp = sess.expires_at if sess.expires_at.tzinfo else sess.expires_at.replace(tzinfo=timezone.utc)
        if exp <= datetime.now(timezone.utc):
            return None
        user = db.get(UserAccount, sess.user_id)
        return user if user and user.is_active else None

    def revoke_token(self, db: Session, raw_token: str) -> bool:
        tok_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        sess = db.scalar(select(UserSession).where(UserSession.token_hash == tok_hash))
        if not sess:
            return False
        sess.revoked = True
        db.commit()
        return True

    def create_organization(self, db: Session, name: str, owner_user_id: str) -> Organization:
        org = Organization(org_id=f"org_{uuid.uuid4().hex[:10]}", name=name.strip(), owner_user_id=owner_user_id)
        db.add(org)
        db.add(OrganizationMember(org_id=org.org_id, user_id=owner_user_id, role="ORGANIZATION_ADMIN"))
        db.commit()
        db.refresh(org)
        return org

    def check_tenant_access(self, db: Session, org_id: str, user_id: str) -> bool:
        member = db.scalar(
            select(OrganizationMember).where(OrganizationMember.org_id == org_id, OrganizationMember.user_id == user_id)
        )
        return member is not None

    def evaluate_policy(self, db: Session, actor: str, role: str, action: str, resource: str, org_id: str | None = None) -> tuple[str, str]:
        perms = ROLE_PERMISSIONS.get(role, set())
        if "*" in perms or action in perms:
            if action in {"deploy", "delete", "manage_credentials"} and role not in {"SUPER_ADMIN", "ORGANIZATION_ADMIN"}:
                decision, reason = "REQUIRE_APPROVAL", f"Role '{role}' requires human approval for '{action}'."
            else:
                decision, reason = "ALLOW", f"Role '{role}' permitted for '{action}' on '{resource}'."
        else:
            decision, reason = "DENY", f"Role '{role}' lacks '{action}' permission."

        db.add(SecurityAuditLog(actor=actor, role=role, org_id=org_id, action=action, resource=resource, decision=decision, reason=reason))
        db.commit()
        return decision, reason

    def report_incident(self, db: Session, event_type: str, severity: str, affected_resource: str, details: str = "") -> SecurityIncident:
        inc = SecurityIncident(
            incident_id=f"inc_{uuid.uuid4().hex[:10]}",
            event_type=event_type,
            severity=severity,
            affected_resource=affected_resource,
            details=details,
        )
        db.add(inc)
        db.commit()
        db.refresh(inc)
        return inc


security_service = SecurityService()
