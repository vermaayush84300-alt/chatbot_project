# Prioritized system upgrade plan

This plan follows the stages in the supplied master prompt. Stage 1 is complete as documentation only. The next stage requires user approval per that prompt.

## Stage 1 — Complete project audit: complete

Created project audit, module status, architecture map, risk register, and this prioritized plan. No source code or runtime state changed. No tests/containers were run.

## Stage 2 — Global architecture and contracts (next, after approval)

1. Resolve project-scoped Git root/worktree so later changes cannot touch unrelated profile files.
2. Define principal/session, tenant/resource authorization and approval contracts before module feature changes.
3. Map domain ownership and relationships; define migration conventions and database path configuration for local and container environments.
4. Define versioned execution/job, integration action, evidence and error contracts; document trust boundaries and data classification.
5. Decide durable worker/queue design against project scale and compatibility; do not migrate database/framework without approval and a documented reason.

## Stages 3–9 — Module improvements

### Stage 3: Module 1

Preserve planning behavior; enforce identity/resource scope, approval principal and plan version semantics. Verify realistic decomposition, DAG invariants, editing and approved plan handoff.

### Stage 4: Module 2

Implement durable dispatch/claim/lease/retry/cancel/recovery contracts and worker lifecycle. Preserve task state machine, tools, reports and UI. Ensure only approved plan versions execute.

### Stage 5: Module 3

Enforce tenant/permission filtering in create/search/retrieve/update/ingest paths, define production vector backend boundary, and move long ingestion/consolidation to durable jobs.

### Stage 6: Module 4

Implement encrypted credential access/rotation and centrally authorized connector/action paths; keep approvals bound to authenticated reviewers and immutable action parameters; verify real connector outcomes.

### Stage 7: Module 5

Tie benchmarks and evaluations to actual evidence, report sample sizes and scoring semantics, constrain recommendation/prompt changes behind human approval and verified rollback.

### Stage 8: Module 6

Wire verified authentication, role assignment controls, resource/tenant authorization, security audit access controls, incident lifecycle and data minimization across all modules.

### Stage 9: Module 7

Add migrations, explicit persistent DB storage, durable worker operations, truthful readiness/health, structured logs/metrics/traces, tested backups/restores, and actual staged deployment/rollback.

## Stages 10–15 — Integration, verification, delivery

10. Verify configured AI providers using real provider requests; keep secrets out of source/logs and distinguish mocked from real tests.
11. Connect every frontend control to implemented APIs and expose loading, error, empty, approval, and verified-result states.
12. Exercise plan → approval → execution → artifacts/evidence → evaluation → memory flow with identity and tenant boundaries.
13. Run security/reliability audit and address critical/high findings before production claims.
14. Run focused unit/integration/e2e/regression tests and only claim performance/load/security tests that actually ran.
15. Update system/module docs, migrations/deployment instructions, known limits, and final stage-by-stage evidence report.

## Acceptance gates

- Do not advance a module while critical identity/tenant risks undermine its operations.
- Do not label an action complete from a stored row alone; verify observed effects and preserve failure/unknown states.
- Keep backward compatibility unless a specific change is documented and approved.
- Report current evidence and unverified items separately; no fabricated live-service or test outcomes.
