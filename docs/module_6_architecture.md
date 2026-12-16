# OpenCrewBot 2.0 — Module 6 Architecture

- **Auth & Sessions (`backend/app/governance/services/security_service.py`):** User registration, login, token verification, session revocation.
- **RBAC & Policy Engine:** Deterministic policy evaluation (`ALLOW`, `DENY`, `REQUIRE_APPROVAL`) before sensitive operations.
- **Tenant Isolation:** Organization ownership checks on tenant-scoped endpoints.
- **Incident & Audit Management:** Append-only `SecurityAuditLog` and `SecurityIncident` lifecycle.
