# Module 6 architecture — Stage 1 proposal

## Existing application shape

FastAPI routers are composed in `backend/app/main.py`; SQLAlchemy models are registered by `backend/app/database/db.py`. The current layout already has a governance package (`models/security_models.py`, `services/security_service.py`, `api/security_routes.py`). It should be extended as a cross-cutting service layer, not duplicated as a second application. The frontend is a Next.js operations hub with section navigation in `frontend/components/Sidebar.tsx` and rendering/state in `frontend/app/page.tsx`.

Persistence currently uses SQLAlchemy metadata creation at startup rather than versioned migrations. Existing records span planning, execution, memory, integration, evaluation, evidence and operations. Schema evolution is therefore a compatibility risk and must be planned before introducing ownership foreign keys or changing existing tables.

## Target component boundaries

These are logical service interfaces, not a requirement to create one package per box:

| Component | Responsibility | Existing reuse |
| --- | --- | --- |
| Identity provider adapter | Resolve authenticated human/service actor and session state | `UserAccount`, `UserSession`, `SecurityService.verify_token` (currently not wired to routes) |
| Tenant/resource scope | Verify membership and resource ownership before retrieval or mutation | `Organization`, `OrganizationMember`; Module 3 visibility checks |
| Authorization engine | Deterministic action/resource decision and decision record | `ROLE_PERMISSIONS`, `evaluate_policy` (currently caller-context based and role-only) |
| Agent security adapter | Bind registered agent to execution-scoped tools/resources | Module 1 agent registry; Module 2 `ToolExecutor` allowlist and tool metadata |
| Policy repository/evaluator | Versioned policy lifecycle, validation, simulation and activation | No versioned policy model found; basic static role mapping only |
| Approval adapter | Reference existing exact-action review records | Module 1 plan approvals, Module 2 execution approvals, Module 4 action approvals, Module 5 improvement approvals |
| Privacy/data protection | Classification, access checks, minimized/exportable data and retention hooks | Module 3 memory scopes/access log, secret redaction in memory service |
| Secrets adapter | Controlled access to integration credentials and external secret manager | Module 4 integration credential model; current local encoding is reversible base64 |
| Audit/evidence | Append-oriented security event and privacy-safe evidence reference | Security/integration/memory logs; shared `EvidenceRecord` service |
| Incident service | Evidence-backed incident lifecycle and assignments | `SecurityIncident` exists with only a small subset of lifecycle fields |
| Security API | Authenticated, tenant-scoped security management and reporting | Existing `/api/v1/security/*` and `/api/v1/auth/*` routes need redesign/enforcement |
| Security UI | Operational views over real, authorized APIs | Existing operations hub and API helper; no governance navigation section found |

## Request and tool flow target

```mermaid
flowchart LR
  Client[Frontend or service client] --> Auth[Identity adapter]
  Auth --> Actor[Trusted actor context]
  Actor --> Scope[Tenant and resource scope]
  Scope --> Policy[Authorization and policy decision]
  Policy -->|DENY| Audit[Audit and evidence]
  Policy -->|REQUIRE_APPROVAL| Approval[Existing approval adapter]
  Approval --> Audit
  Policy -->|ALLOW| Domain[Module 1–5 service]
  Domain --> Guard[Tool, memory, integration guard]
  Guard --> Audit
  Audit --> Evidence[Filtered Module 5 evidence]
```

Every adapter must receive identity and scope from trusted server context, not from an agent prompt or unverified request fields. A tool call must be authorized again at execution time, even if planning checked the agent's declared permissions. Changed action parameters require a fresh approval decision.

## Interface contracts to introduce in Stage 2

- `ActorContext`: immutable actor ID/type, authenticated session/service identity, organization membership context, and correlation ID.
- `ResourceRef`: resource type/ID plus verified organization/project ownership loaded server-side.
- `AuthorizationRequest`: actor, action, resource, execution/agent context, and relevant validated attributes.
- `AuthorizationDecision`: decision ID, ALLOW/DENY/REQUIRE_APPROVAL, reason code, policy ID/version, timestamp, correlation ID, and optional approval reference.
- `ApprovalReference`: approval system/type, record ID, exact action/parameter digest, status, expiry and reviewer identity.
- `SecurityEvent/Evidence`: minimized references and outcomes; no raw credentials, tokens, passwords or unrestricted sensitive payloads.
- `SecretsProvider`: scoped `get`, `rotate`, and `revoke` operations returning secret material only to the authorized backend connector that needs it.

## Deployment and compatibility notes

Keep current public URL paths where feasible, but change request identity fields to derive from authenticated context. Breaking response changes should be versioned or staged. Existing default SQLite and `create_all` behavior is suitable for the current local prototype but does not provide controlled schema migrations or database-enforced tenant isolation. Do not assume row-level security exists. Existing project, plan, execution, memory, integration, artifact, and evaluation records do not show a uniform organization ownership key; a safe migration needs explicit ownership reconciliation.

The frontend is not a security boundary. It can present permissions and hide actions for usability, but every operation remains enforced by backend services. No Module 6 UI should show secret values or invent security metrics.
