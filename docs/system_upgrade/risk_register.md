# Risk register — Stage 1

Severity labels are preliminary source-inspection assessments. Exploitability and deployed exposure were not tested.

| ID | Risk | Severity | Evidence / impact | Priority response |
|---|---|---|---|---|
| R1 | No shared authenticated authorization boundary | Critical | Session verification is not wired globally; many read/write APIs lack identity enforcement. Data/actions can be exposed or changed by unauthenticated callers depending on deployment. | Stage 2/8: define principal dependency and enforce route + resource policy. |
| R2 | Caller can choose privileged role at registration | Critical | Registration input includes role and service persists it; self-registration can yield privileged policy role. | Disable public role selection; restrict bootstrap/admin assignment and audit. |
| R3 | Caller-supplied actor/reviewer/org/user IDs trusted | Critical | Policy evaluation, org creation/member verification, and multiple approvals accept identity claims in request payload/query. | Derive identity from verified session; bind approvals and tenancy to principal. |
| R4 | Tenant isolation is incomplete | Critical | Many domain models do not carry organization/owner scope; no consistent query filters. | Add tenant ownership/migrations and negative cross-tenant tests before multi-user production. |
| R5 | Integration secrets are reversibly encoded | High | `encoded_secret` uses Base64 encode/decode rather than encryption. DB disclosure exposes credentials. | Use encrypted secret manager/adapter, rotation, access audit, and migrate/remove old values. |
| R6 | No durable worker or job consumer | High | Execution uses in-process tasks; ops job endpoint only inserts `QUEUED`; memory/evaluation work is synchronous. Restarts can strand/lose work. | Define and implement durable queue/worker with leases, recovery, idempotency and lifecycle tests. |
| R7 | Database migration and container persistence gaps | High | Startup calls `create_all`; no migration tool found. Compose volume `/app/data` may not contain actual SQLite file given image path resolution; non-root write path risk. | Establish migrations and explicit DATABASE_URL under mounted writable storage; verify container restart persistence. |
| R8 | Operations labels overstate verified outcomes | High | Deployment rows are created as `ACTIVE`; backup `verified` means creation/checksum, not restore; health is constant `ok`. | Rename/model states around verified facts; implement restore and deployment health checks. |
| R9 | API key is optional and not identity | High | `verify_write_access` allows writes when `API_ACCESS_TOKEN` is empty and cannot provide user/tenant scoping when set. | Require fail-closed production config and replace with identity-bound authorization. |
| R10 | Chat/provider not verified live in current environment | Medium | Chat uses real provider adapter, but runtime has been observed in fallback when no credentials/provider config are present. | Configure a test provider securely and run an actual, non-mocked request; report provenance. |
| R11 | No production telemetry or meaningful readiness checks | Medium | Text logging; no trace/metrics exporter; health response uses static DB label/status. | Add structured logs, correlation propagation, readiness dependency checks and metrics. |
| R12 | Git root resolves above project | High | `git rev-parse --show-toplevel` resolves to `C:/Users/verma`, not this project directory; status enumerated unrelated profile data. | Create/attach correct project-scoped Git root before staging or cleanup. |
| R13 | External connector and webhook outcomes may be local/simulated | Medium | Connector abstractions exist, but source/test inventory does not establish real external provider operation. | Label simulation, gate real connectors, verify provider effects and unknown outcomes. |
| R14 | No configured production build/deploy/security pipeline | Medium | CI runs tests/build only; no container scan, security scan, staging release or production approval pipeline found. | Add staged release controls after identity, migration, and deployment contracts are defined. |

## Stage 1 limitation

This register identifies code-level risks. It does not assert that the application is internet-exposed or that a specific exploit was executed. Runtime/container/network/security verification belongs in later approved stages.
