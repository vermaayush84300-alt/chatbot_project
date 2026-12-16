# Module 7 compatibility report — Stage 1

## Compatibility approach

Module 7 should extend the current modular FastAPI/SQLAlchemy application and reuse module-owned state. It should not replace Module 2's execution state machine, Module 3's ingestion record, Module 4's external-action approval/idempotency records, Module 5's evaluation state, or Module 6's security decisions. The current `JobQueueRecord` should be evaluated as a metadata/state table and extended only if it can meet durable dispatch requirements; do not build a second table with duplicate job truth.

## Module-by-module integration surface and risks

| Module | Existing operational surface | Compatibility risk / recommended handling |
| --- | --- | --- |
| 1 — Planning | FastAPI planning routes; plan/task persistence; SQLite/SQLAlchemy | Preserve routes and plan persistence. Queue background work only where it is genuinely long-running; keep plan validation synchronous if it is bounded. |
| 2 — Execution | Persistent `ExecutionSession`/`ExecutionTask`, state machine, events, task scheduler, retry counts, semaphore per execution; API creates an in-process `asyncio` task and worker threads | Highest integration risk. Introduce durable dispatch around existing execution/session state; do not create parallel task status records. Recover only states for which idempotent resumption is defined. Ensure multiple worker processes cannot run the same task concurrently. |
| 3 — Memory | Persistent memory/version/embedding/ingestion records; ingestion invoked directly from API; deduplicates by execution ID | Reuse ingestion job and memory identity; move expensive ingestion/reindex work to a worker only with per-record idempotency and consistent job/result commit behavior. Preserve visibility checks. |
| 4 — Integrations | Synchronous connector call, external action, idempotency key, status, parameter digest, approval record with expiry and audit log | External operations can have unknown outcomes. Retry only when provider idempotency/reconciliation permits; preserve approval parameter hash and expiry; do not repeat a non-idempotent operation after timeout blindly. |
| 5 — Evaluation | Persistent benchmark/evaluation/recommendation/deployment records; evaluation APIs execute work synchronously | Separate queue execution from evaluation domain records. Keep benchmark input/version and result provenance. Preserve human approval, regression, deployment, rollback workflow; infrastructure must not mark deployment active on metadata alone. |
| 6 — Governance | User/session, organization, static RBAC/policy, audit/incident foundations | Ops/deployment/config/backup/log endpoints require trusted identity and fail-closed policy first. Existing optional `X-API-Key` is not per-user authorization. Do not bypass/duplicate current Module 5 or 4 approvals. |
| 7 — Operations stub | `JobQueueRecord`, `BackupRecord`, `AlertRecord`, `PlatformDeployment`; `/api/v1/ops/*`; simple Operations Center | Reuse table/API/UI only after correcting semantics. Queue inserts have no consumer; checks are static/manual; deployment insert sets `ACTIVE`; backup flag means checksum metadata at most, not restore-tested. |

## Database compatibility

The database is SQLAlchemy with one configured engine. The default is a local SQLite file, and startup uses `Base.metadata.create_all()`. No migration framework was found. `create_all()` can create new Module 7 tables but cannot safely add/alter columns or introduce required foreign keys in an existing database. Any migration plan must retain existing plan/execution/memory/integration/evaluation/security/ops data and define rollback behavior. Preserve configured external database URLs; do not hardcode SQLite into operational services.

SQLite has `check_same_thread=False` in the engine, but this is not a distributed locking, lease, or multi-worker concurrency guarantee. A future queue backend and database must be selected together with clear production support and migration scope.

## Container and local startup compatibility

- Compose currently starts two services and no database/broker. The backend container runs as UID 1000; the data volume mounts at `/app/data`.
- The backend Docker image copies requirements and `app/`, not `.env`; Compose does not set `DATABASE_URL`.
- The default database URL derives from the resolved source root; under the image layout it does not point at the mounted `/app/data` volume. The default path may be outside writable locations for the non-root runtime user. Compose startup and persistence therefore need a targeted fix and smoke test before claiming the container path is supported.
- Backend image's health check targets the current Module 1 health route. It checks an API path, not separate process liveness/readiness or worker/broker readiness.
- Frontend runtime configuration is `NEXT_PUBLIC_API_URL`; preserve local development and document the distinction between browser-reachable API host and container-internal service DNS.

## CI/CD compatibility

Existing `.github/workflows/ci.yml` runs backend tests and frontend test/build for pushes/PRs to `main`. Build/test workflows can be extended additively. No deployment provider, environment, GitHub environment protection, or production approval configuration is present in repository source. A staging or production deploy must not be added with guessed credentials/targets; it needs the actual target and secrets configured outside the repository.

## Security and operational compatibility

- Admin APIs must use Module 6 trusted actor/policy checks; current optional API-key behavior is inadequate for deployment/backup/configuration access.
- Logs and metrics must not duplicate raw tool payloads, prompt content, credentials or private memory.
- Worker payloads should reference existing domain IDs rather than snapshot secret-bearing records.
- Backup files contain full database content and require restricted storage, retention, and encryption decisions.
- Deployment status, backup verification, worker readiness, and service health must reflect successful procedures/probes rather than a record's default value.

## Stage 1 conclusion

The repository has reusable foundations for execution persistence, operations metadata, Docker/CI, and frontend operations. It does not yet have a production infrastructure runtime: there is no durable queue/worker, migrations, dependency readiness model, metrics/tracing stack, automated alert engine, restore-tested backup, or deployment executor. The most material immediate compatibility issue is the backend container's default SQLite location versus the mounted data volume. Implementation should proceed incrementally after the Stage 2 architecture decisions in `implementation_plan.md`.
