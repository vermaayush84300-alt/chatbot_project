# Existing security audit — OpenCrewBot 2.0

**Scope:** Read-only inspection for Module 6 Stage 1. This audit reports observed repository behavior; it is not a penetration test or deployment review. No code was changed as part of this audit.

## 1. Current authentication implementation

`backend/app/governance/models/security_models.py` defines `UserAccount` with a password hash and `UserSession` with a hashed opaque token, revocation flag and expiry. `security_service.py` implements registration, password hashing with PBKDF2-HMAC-SHA256 (100,000 iterations and a random salt), login, token verification and revocation. Login issues a 12-hour opaque token and stores its SHA-256 hash.

Critical enforcement gap: `verify_token()` is not referenced by API dependencies or route handlers. The frontend API helper has no login/session flow or authorization header. Registration accepts a caller-selected role, including `SUPER_ADMIN`, and there is no registration bootstrap restriction, login rate limiting, account lockout, password reset, refresh-token rotation/reuse detection, MFA, OAuth adapter, or secure cookie/CSRF flow visible. Logout accepts a raw token as a query parameter. Inactive accounts are not rejected in the shown login path. A separate optional `API_ACCESS_TOKEN`/`X-API-Key` dependency is applied to selected writes; if unset, it allows access.

## 2. Current authorization implementation

`ROLE_PERMISSIONS` is a static role-to-action mapping. `evaluate_policy()` checks only action membership/role, with a few sensitive actions returning `REQUIRE_APPROVAL`, and stores a basic audit row. It does not evaluate resource ownership, project scope, agent/execution context, policy versions or validated ABAC attributes. The policy evaluation endpoint accepts actor and role from the request, so it is not an authoritative authorization endpoint. The function is not wired as a general dependency across Modules 1–5.

Module 2's `ToolExecutor` checks `tool_id` against a caller-provided allowed-tools tuple. Tool metadata has required permissions, but the shown wrapper does not evaluate those permission labels centrally. Module 4 has its own agent-operation permission check. Module 3 has its own memory visibility check. These are useful local controls but do not form a shared authorization engine.

## 3. Existing user and organization models

`UserAccount`, `Organization`, and `OrganizationMember` exist. Membership check is implemented as `check_tenant_access()` and exposed by a verify-member endpoint that accepts a caller-provided `user_id`. Organization creation takes caller-provided `owner_user_id`; route does not require an authenticated actor. There is no consistent organization/project foreign key on plans, execution sessions, memories, integrations, artifacts or evaluation records. Membership has no uniqueness constraint on `(org_id, user_id)` in the model shown.

## 4. Existing agent permission system

The planning registry stores agent `permissions` as strings and uses them in agent matching/selection. Agent definitions are persisted in `AgentRecord.permissions_json`; the agent update schema/service can update permission strings. Existing write routes use the optional API key check where applied, but there is no dedicated security identity, organization/project binding, permission version, execution scope, resource scope or central tool authorization service. No protection against agent self-escalation is enforced by the current governance service.

## 5. Existing Module 4 credential vault

`IntegrationCredential` stores `masked_hint` and `encoded_secret`. `integration_service.py` encodes secrets with Base64 and decodes them before passing to connectors. Base64 is reversible encoding and is not encryption. Credential values are omitted from the integration output schema and masked hints are returned, which is useful, but a production secret manager/encryption adapter, rotation/revocation workflow, environment scoping, tenant ownership and centralized credential-access audit are not evident. Treat the current database field as a local-development credential store only.

## 6. Existing approval workflows

- Module 1 planning approval: `ApprovalRecord` and `ApprovalService` validate plan DAG and record decision, reviewer string and comment.
- Module 2 execution approval: `ExecutionApproval` tracks proposed action, risk, status, reviewer string and decision comment.
- Module 4 integration approval: `ActionApproval` binds action and parameter hash, expires, and rejects changed parameters when approving; reviewer is a supplied string.
- Module 5 improvement recommendation: recommendation approval followed by deployment/rollback records.

These are valuable workflows to reuse. They are not consistently bound to authenticated approvers. Several approval endpoints use the optional API key guard and accept a reviewer field supplied by the client. Approval model/route behavior needs a full Stage 2 pass to verify expiry and self-approval constraints across each workflow.

## 7. Existing audit logging

There are `SecurityAuditLog`, `IntegrationAuditLog`, `MemoryAccessLog`, execution event/tool-call records, approval records, and shared `EvidenceRecord`. Security audit captures actor, role, optional org ID, action, resource, decision, reason and time; read API returns latest rows. These are ordinary SQL rows with no append-only database enforcement or authenticated read/export guard evident in the inspected security routes. Security audit fields lack actor type/ID separation, resource ID, correlation ID, approval/policy references and result metadata. Audit listing does not include org scope. Payload minimization varies by subsystem and requires review.

## 8. Existing database architecture

SQLAlchemy ORM models share one configured database and are initialized through `Base.metadata.create_all()` in `backend/app/database/db.py`. Default is a local SQLite file; `database_url` is configurable. No Alembic or other migration tooling was found in backend dependencies/source. `create_all` does not evolve existing columns or safely migrate legacy records. Many tables use string IDs and JSON text fields. Foreign keys exist within module-owned plan/execution/integration records, but tenant-level ownership is not universal.

## 9. Existing security weaknesses and gaps

1. Authentication token validation is implemented as a service method but not used to protect normal APIs.
2. Role assignment is self-selected during public registration; identity/role parameters are trusted by policy endpoints.
3. The optional global API key is not user identity or per-user authorization and allows requests when unset.
4. Read access and security management routes have no visible authentication dependency.
5. Tenant membership is a standalone check, not a query-layer scope across resources; ownership keys are missing on many module records.
6. Local integration secrets are reversibly Base64 encoded.
7. Approval reviewers are caller-provided strings; cross-module approval authorities/self-approval are not centrally enforced.
8. Agent permission labels and tool allowlists are not centrally verified against trusted, versioned execution identities at every operation.
9. No versioned policy lifecycle, safe activation/rollback, retention/classification system, session lifecycle controls, or incident investigation history is present in the inspected Module 6 package.
10. Security incident model/route is basic: `OPEN` status and free-form details, without the requested lifecycle, assignment, evidence links, history or access-control surface.
11. Existing audit and evidence schemas are useful but lack comprehensive policy/approval/tenant references and access controls.
12. Generic CORS configuration and development settings exist; production deployment controls were outside this repository inspection.

## 10. Components that can be reused

- `UserAccount`, `UserSession`, `Organization`, `OrganizationMember`, and security audit/incident table foundations.
- Existing security service hashing/session methods, after correcting lifecycle and enforcement gaps.
- Module 1 approval records and plan revalidation.
- Module 2 tool registry/executor, execution approvals/events, task and artifact IDs.
- Module 3 memory visibility scopes/access logs and redaction helpers.
- Module 4 integration operation policy, exact parameter hash approvals, audit and HMAC webhook verification.
- Module 5 recommendation governance, deployments/rollback and evaluation flows.
- Shared evidence model/service for Modules 1–4 → Module 5.
- Existing API router composition and operations hub for future UI extension.

## 11. Missing components

- Trusted actor dependency applied to every protected route and service boundary.
- Registration/bootstrap policy, lockout/throttling, account status enforcement, safe session lifecycle and optional MFA/IdP integration.
- Resource/action/tenant-aware central decision object and policy version store.
- Consistent organization/project ownership and scoped query helpers.
- Agent security identity/profile, permission versioning, execution scope, limits and revocation enforcement.
- Central privacy classification/access/retention/export/deletion workflow.
- Production secrets adapter integrated with Module 4 source of truth.
- Approval abstraction bound to authenticated approvers and exact action data.
- Append-oriented, scoped security audit/evidence and evidence-filtered Module 5 handoff.
- Evidence-linked incident lifecycle, assignments, investigation notes and audit history.
- Security center API/frontend views, authenticated user context, and automated security boundary tests.
- Explicit DB migration strategy for deployment databases.

## 12. Compatibility risks

- Adding identity dependencies can change previously open API behavior and require frontend session support.
- Requiring tenant ownership affects legacy data lacking `org_id`; ownership must be reconciled rather than guessed.
- Adding foreign keys or non-null ownership columns cannot be handled by `create_all()` on existing databases.
- Existing approval APIs use reviewer fields and response formats that may need additive compatibility periods.
- Replacing credential encoding needs a plan for existing local secrets; migration must not silently lose or expose values.
- Central checks added inside tool/integration/memory paths may alter workflows that currently rely on in-memory permissions or test fakes.
- Security UI must distinguish unavailable/unconfigured controls from a healthy posture and show only real API results.

## 13. Recommended implementation sequence

See [implementation_plan.md](implementation_plan.md) for phased sequencing. The order is: settle migration/bootstrap assumptions; wire trusted authentication; enforce actor/tenant/resource scope; centralize authorization and execution-bound agent permissions; reuse existing approvals; integrate secret provider; add privacy/safety/audit/evidence/incidents; then build the real-data Security Center and run boundary/regression checks.

## Repository areas inspected

`backend/app/main.py`, `config.py`, `database/db.py`, `database/crud.py`, planning/approval services and models, execution models/routes/tools, memory models/services/routes, integration models/services/routes, evaluation models/services/routes, evidence models/service, governance models/service/routes, operations models, frontend app/sidebar/API/types, requirements, README, and existing focused tests. Existing tests were not run during this Stage 1 documentation-only audit.
