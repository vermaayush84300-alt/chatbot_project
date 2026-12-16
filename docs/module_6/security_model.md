# Module 6 security model — Stage 1

## Scope and assumptions

This is a design baseline based on repository inspection, not a claim that controls are already enforced. The system is currently a local-development-oriented FastAPI/SQLite application. No trusted deployment identity provider, organization provisioning process, production secret manager, or database migration tool was identified.

## Trust boundaries

1. External user/service request → backend identity resolution.
2. Authenticated actor → organization and resource lookup.
3. Planner/agent output → backend authorization and tool execution.
4. Integration connector → external provider and credential material.
5. Retrieved memory, uploaded documents, webpages, and tool results → agent context as untrusted content.
6. Operational/security data → Module 5 evidence and evaluation.
7. Frontend → API; UI visibility does not grant access.

## Protected assets

- User identities, password hashes, sessions and organization membership.
- Plans, execution records, tool calls, artifacts/files, memories and evaluation data.
- Integration configuration, API/OAuth credentials and webhook secrets.
- Agent tool/resource permissions and execution context.
- Approval decisions, security policies, audit records and incident evidence.

## Principals and authorization

Principals should be humans, service identities, and registered agents. An agent is not a user and cannot create or elevate its own permissions. Agent authority should be bound to its registered profile, organization/project scope, execution ID, allowed tools/resources, limits and profile version. Human access is resolved from the authenticated session and organization membership.

Authorization should be deterministic and fail closed. Resolve current actor, membership and resource ownership on the backend; then evaluate action + resource + scope + relevant validated attributes. The result is ALLOW, DENY, or REQUIRE_APPROVAL with stable reason/policy/version and correlation references. LLM-generated text must never be an authorization input that can grant access. Separate permission to request an action from permission to approve it.

## Data classification baseline

| Class | Examples | Default access |
| --- | --- | --- |
| PUBLIC | Public source references and intentionally public artifacts | Read if resource is public and policy permits |
| INTERNAL | Operational metadata, ordinary project artifacts | Authenticated organization/project members |
| CONFIDENTIAL | User feedback, private project context, nonpublic evaluation content | Explicit resource scope and least privilege |
| RESTRICTED | Credentials, authentication material, restricted memory, incident evidence, sensitive personal data | Specific backend service or authorized reviewer; never general agent context |

This is a proposed baseline. Existing data has no general classification field, and no claims of encryption-at-rest support are made here.

## Threats and planned controls

| Threat | Current evidence/gap | Stage 2 control direction |
| --- | --- | --- |
| Unauthenticated or forged identity | Token verification exists but is not attached to normal routes; several APIs accept actor/role/user IDs directly | Shared route dependency; server-derived actor; explicitly public route inventory |
| Privilege escalation | Public registration accepts role, including privileged role values; agent permissions can be edited via existing agent management API | Restrict role assignment/bootstrap; privileged changes require authorized distinct approval; agent profiles server-managed |
| Cross-tenant access | Membership check exists as standalone endpoint; application resources mostly lack organization keys | Scope resource queries and mutations by verified membership/ownership; reconcile legacy records |
| Credential disclosure/use | Module 4 local secret encoding is base64 and connector service decodes it | Replace with a vetted secret provider or encryption design; narrowly scoped secret access; redact all logs/outputs |
| Unsafe tool operation | Tool allowlist and logging exist, but allowlist is passed into executor and tool-level required permissions are not centrally resolved there | Recheck signed/trusted execution profile at invocation; validate parameter schema and resource scope; bind approvals to parameters |
| Malicious retrieved instructions | Memory service has a few pattern-based checks and secret redaction; no broad prompt-injection detector or provenance policy found | Mark external text untrusted, preserve provenance, isolate instructions, validate requested actions independently |
| Approval forgery/self-approval | Approval APIs commonly accept reviewer strings; identity is not derived from session | Bind reviewer to authenticated principal, enforce approver role/separation, exact action digest and expiry |
| Audit tampering/leakage | Logs are normal mutable SQL rows; no append-only enforcement, complete metadata model, or authenticated audit read found | Restrict writes/reads, minimize payloads, actor/scope/correlation references, retention/export policy and integrity controls |
| Abuse/credential stuffing | No login throttling, lockout, MFA, reset, refresh rotation or anomaly controls found | Rate limiting, lockout/step-up policy, secure session lifecycle; choose external IdP/MFA scope |
| Stale or unsafe policy | Static role dictionary only; no policy versioning, activation, rollback or simulation entity found | Versioned policy draft/test/approve/activate workflow with immutable decision references |

## Audit and incident expectations

Capture actor and target references, action, decision, reason/policy version, result, timestamp, correlation, approval reference and safe evidence reference. Avoid raw secrets, bearer tokens, passwords, and unrestricted sensitive payloads. A security incident must be evidence-backed and distinguish a detected attack signal from an ordinary application error. Lifecycle changes and investigation notes require authorization and audit history.

## Approval separation

Sensitive operations should bind approvals to the exact operation, parameters (or canonical digest), requester, authorized approver, expiry and status. The requester/agent cannot approve its own restricted action. Any change in action or parameters invalidates prior approval. Existing approval records are useful starting points, but their reviewer fields are currently strings rather than authenticated identities.

## Known limits

Prompt injection cannot be eliminated by pattern matching. Risk reduction requires untrusted-content handling, least privilege, independent tool authorization, schema validation, output checks, and human review for high-risk actions. Current SQLite table creation is not a migration strategy and does not establish tenant isolation. This document recommends controls; it does not assert that these controls have been implemented.
