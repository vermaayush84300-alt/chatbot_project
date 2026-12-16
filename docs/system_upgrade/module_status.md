# Module status — Stage 1

Status here means observed implementation maturity, not acceptance or production certification.

| Module | Existing foundations | Status | Highest priority gap |
|---|---|---|---|
| 1. Planning | NLU/provider fallback, goal extraction, task decomposition, registry, DAG validation, persistence, approval UI/API | Implemented prototype; covered by unit/API tests in repository | Authenticated identity, tenant scoping, plan version history and enforceable approvals |
| 2. Workforce execution | Persisted task/session/event/tool/artifact records, scheduler, specialists, state machine, execution UI | Implemented in-process execution; tests present | Durable dispatch, leases, cancellation and restart recovery |
| 3. Memory | Persistent records, vector abstraction, retrieval, knowledge graph records, review/audit UI/API | Implemented local/persisted prototype; tests present | Tenant-aware retrieval and durable ingestion worker / production vector backend evidence |
| 4. Integrations | Connector abstraction, actions, approvals, idempotency, webhooks, audit | Partial/local connector framework; tests present | Real connectors, encrypted credentials, identity-bound approval and verified external outcomes |
| 5. Evaluation | Evaluation/benchmark/experiment/recommendation models, APIs, UI, shared evidence | Partial evaluation workflow; tests present | Reproducible evaluation tied to real execution evidence; controlled promotion/rollback |
| 6. Governance/security | Account/session/policy/organization/audit/incident foundations | Security primitives present; enforcement incomplete | Wire identity and authorization across every route/resource; fix privilege assignment and secret storage |
| 7. Infrastructure/DevOps | Compose, Dockerfiles, SQLite backups, ops metadata APIs/UI, health endpoint, CI | Operations prototype; not production infrastructure | Migrations, durable worker, reliable DB volume, restore tests, telemetry, actual deployment/rollback |
| AI gateway/chat | Multiple provider adapters, chat API and UI, fallback errors | Code path implemented; live-provider availability unverified | Real configured provider request and operational config visibility |

## Cross-cutting observations

- Persistence is shared through SQLAlchemy, but module-local records do not consistently carry organization/owner scope.
- Shared evidence is a useful seam for evaluation, but must not contain secrets, prompt internals, or chain-of-thought.
- A dashboard/API/model should not be counted as a completed operational capability until its action is executed, its outcome is verified, and failures are visible.
- Repository tests are present; no fresh Stage 1 test run is claimed.
