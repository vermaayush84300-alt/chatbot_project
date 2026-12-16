# Module 6 implementation plan — Stage 1 audit

## Purpose

Establish an evidence-based implementation sequence for the AI Governance, Security and Trust Engine while preserving the existing Modules 1–5. This document records Stage 1 only. The brief explicitly directs the work to stop after the audit and wait for a later Stage 2 instruction.

## Current architecture

- Backend: FastAPI, SQLAlchemy 2, Pydantic 2; route groups are registered in `backend/app/main.py`.
- Persistence: configured through `DATABASE_URL`/`database_url`, defaulting to local SQLite. `Base.metadata.create_all()` is used at startup; there is no migration framework visible in the repository.
- Frontend: Next.js 14, React, TypeScript and Tailwind. A single operations hub renders Module 1–4 sections and calls the API through `frontend/services/api.ts`.
- Existing shared seams: Module 2's tool executor and execution approvals; Module 3's memory access checks and access log; Module 4's integration permission/risk checks, credential records and approvals; Module 5's evaluation and improvement governance; shared evidence records currently described as Modules 1–4 → Module 5.
- Module 6 seed: `backend/app/governance/{models,services,api}` is already imported into the app and implements a basic authentication/organization/RBAC/policy/audit/incident slice.

## Stage 1 findings

The repository has no end-to-end authenticated identity enforcement on normal application APIs. The Module 6 token verifier is not used by route dependencies. Many write endpoints use an optional shared `X-API-Key` check; when the configured key is empty, that check permits access. Read endpoints are generally public. Module 6 registration accepts a caller-selected role, organization creation accepts a caller-selected owner ID, and policy evaluation trusts caller-supplied actor and role. As written, these interfaces cannot be treated as a security boundary.

Other material gaps are documented in [existing_security_audit.md](existing_security_audit.md). Reuse and proposed interfaces are in [architecture.md](architecture.md), [security_model.md](security_model.md), and [integration_report.md](integration_report.md).

## Recommended implementation sequence (Stage 2+)

1. **Define compatibility and migration approach.** Confirm supported deployment database(s), schema migration expectations, identity bootstrap/admin strategy, API compatibility constraints, and whether this remains a single-organization local deployment or requires immediate multi-tenant operation. Add an explicit migration mechanism before schema changes if production databases must be upgraded safely.
2. **Create shared identity context and fail-closed route dependencies.** Integrate existing session verification into protected API dependencies, remove trust in identity/role fields supplied by requests, define public routes explicitly, and protect sensitive read and write routes. Keep existing API key support only as a clearly scoped service-to-service adapter if required.
3. **Repair identity lifecycle.** Enforce account status and registration policy, role assignment authority, login throttling/lockout, session expiration/revocation behavior, safe logout transport, and session event auditing. Decide refresh-token/MFA/OAuth scope based on product needs; do not claim these exist today.
4. **Establish tenant and resource ownership.** Add membership constraints and query-scoped access to organization-owned plans, executions, memory, files/artifacts, integrations, evaluations, and approvals. Migrate existing unowned records via an explicit reviewed policy; do not infer a tenant silently.
5. **Centralize deterministic authorization.** Introduce a typed actor/resource/action/context decision interface, policy reference/version, reason, correlation ID, and ALLOW/DENY/REQUIRE_APPROVAL outcomes. Apply it at route/service boundaries and the Module 2/3/4 execution boundaries; agents remain unable to self-assign authority.
6. **Preserve and integrate approval systems.** Wrap existing plan, execution, integration, and Module 5 improvement approvals behind a common approval reference/interface. Bind decisions to the exact parameters and expiry; require distinct authorized reviewers for restricted actions.
7. **Harden credential governance.** Replace the Module 4 development base64 encoding with a production-appropriate secret-manager/encryption adapter; keep secret material out of API responses, logs and audit metadata. Introduce rotation/revocation and scoped access hooks without creating a second vault.
8. **Add privacy and safety controls.** Reuse memory scopes and tool allowlists, add classification/access policy abstractions and safe untrusted-content metadata, validate tool arguments/output schemas, and require human review for high-risk actions. Treat prompt-injection defenses as layered risk reduction, not elimination.
9. **Extend audit, evidence, incidents, and Module 5.** Add append-oriented security events and evidence references with minimized payloads; integrate with Module 5 through filtered evidence and tenant-aware policy checks. Add incident lifecycle and authorized investigation operations.
10. **Build the Security and Governance Center.** Add navigation and real API views only after backend capabilities and authorization are stable. Do not add fabricated metric values or nonfunctional controls.
11. **Validate security boundaries and compatibility.** Add tests for unauthenticated access, role escalation, cross-tenant resource access, execution/tool misuse, approval parameter changes/self-approval, secret redaction, policy decisions and Module 5 evidence filtering. Run existing suites to identify regressions after the user authorizes Stage 2.
12. **Document operational controls.** Record bootstrap, secret configuration, migration/rollback, audit retention, incident handling, and deployment limitations.

## Stage 2 exit criteria proposal

Stage 2 should be delivered as small reviewable increments. At minimum, do not claim production-ready security until authentication and authorization are actually enforced at backend boundaries, cross-tenant tests pass, sensitive approvals are identity-bound, secrets are protected by an appropriate storage adapter, and persistent audit/evidence records are scoped and access-controlled.

## Stage boundary

Only the five Stage 1 documents named in the brief are created in this pass. No backend, frontend, schema, or API code was changed.
