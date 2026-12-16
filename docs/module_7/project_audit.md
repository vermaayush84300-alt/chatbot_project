# Module 7 project audit — Stage 1

**Scope:** Source/configuration inspection only, per the Module 7 first-execution instruction. No runtime infrastructure was started, no external services were contacted, and no application code was changed. Statements about runtime behavior below are limited to what the checked-in code/configuration does; deployment assumptions are labeled as risks.

## Repository and technology inventory

| Area | Observed implementation |
| --- | --- |
| Backend | Python 3.11 container image; FastAPI, Pydantic 2, SQLAlchemy 2, Uvicorn. APIs for planning, execution, memory, integrations, evaluation, governance, and operations are mounted in `backend/app/main.py`. |
| Frontend | Next.js 14, React 18, TypeScript and Tailwind; operations UI is `frontend/components/OperationsCenterView.tsx`. |
| Database | SQLAlchemy configured through `DATABASE_URL`/`database_url`. Default is local SQLite at a path derived from `PROJECT_ROOT`. No PostgreSQL service is configured in Compose. |
| Migrations | No Alembic configuration, migration directory, or migration dependency found. Startup imports model modules and calls `Base.metadata.create_all()`, which creates missing tables but does not evolve existing schemas. |
| Queue/broker | No Redis, Celery, RQ, Dramatiq or other broker/worker dependency or service found. `JobQueueRecord` can persist a `QUEUED` row; no consumer was found. |
| Module 2 execution | Execution sessions/tasks/events and statuses are persisted. A start/resume API launches `execution_engine.execute_session()` with `asyncio.create_task()` inside the FastAPI process. The engine uses an in-process semaphore and `asyncio.to_thread()` for synchronous agent task work. No durable external dispatch/recovery service was found. |
| Module 3 background work | Memory ingestion/consolidation runs synchronously in API calls. `MemoryIngestionJob` records ingestion results, but no separate worker consumes it. |
| Module 4 integration processing | Connector operations and approvals execute synchronously in API/service code. Approval gating and action/idempotency records exist, but no integration worker queue was found. |
| Module 5 evaluation | Benchmarks, failure analysis, recommendation/evaluation work are invoked synchronously by API/service paths. No evaluation worker queue was found. |
| Module 6 authorization | A governance package includes user/session, organization, static role permissions, policy decision, audit and incident foundations. Token validation is not wired as a global API dependency; the existing deployment/operations paths use the shared optional API key guard on selected writes rather than identity-bound authorization. See `docs/module_6/existing_security_audit.md`. |
| Docker | Root `docker-compose.yml`, `backend/Dockerfile`, and `frontend/Dockerfile` exist. Compose defines backend and frontend only. Backend runs non-root and has an HTTP health check; frontend uses a builder/runtime image and non-root runtime user. No `.dockerignore` was found. |
| Monitoring/health | Module 1 health and `/api/v1/ops/health` exist. Operations health returns a constant `status: ok` and `database: sqlite-connected`, plus database counts. No `/live` and `/ready` split, Prometheus endpoint, OpenTelemetry SDK/exporter, or host/container metrics collector was found. |
| Logging/tracing | Backend calls `logging.basicConfig` with a human-readable text format. Correlation IDs exist in the shared evidence contract; distributed trace/span propagation and structured JSON logging were not found. |
| Alerts/backups/deployments | `AlertRecord`, `BackupRecord`, `PlatformDeployment` and manual CRUD operations exist. Alerts are manually created, deployment creation inserts a row marked `ACTIVE`, and backup uses SQLite's backup API plus SHA-256. There is no scheduler, restore-test record or real deployment/rollback executor in the inspected Module 7 code. |
| CI/CD | One GitHub Actions workflow runs backend pytest and frontend test/build on pushes and PRs to `main`. No lint/type-check/security scan, container build/scan, staging deploy or production approval workflow was found. |
| Environment | `backend/.env.example` contains empty credential placeholders and local defaults; `.env` is gitignored. There is no environment schema validator or startup environment-specific security validation. |

## Existing reusable components

- SQLAlchemy session/engine and module-owned persistent models.
- Module 2 execution session/task state machine, task scheduler, persisted events, retry counts and configured per-execution `max_concurrency`.
- Module 3 ingestion job record and idempotency by execution ID.
- Module 4 action idempotency keys, exact-parameter digest, expiry-bound approval record and integration audit.
- Module 5 benchmark/evaluation/deployment/rollback domain records and approval flow.
- Module 6 policy/audit/incident records, subject to the enforcement gaps already documented in its audit.
- Module 7 ops tables and endpoint/UI surface as an existing compatibility seam.
- Existing Dockerfiles, Compose file, CI workflow, health endpoint, and database backup API.

## Concrete infrastructure gaps

1. No durable broker, worker process, queue consumer, job claiming/lease protocol, worker heartbeat, cancellation protocol, dead-letter handling or worker restart recovery.
2. Module 2 execution is scheduled in-process; a process restart can terminate active coroutines/threads even though session/task rows persist.
3. Module 3/4/5 long-running operations are synchronous request work rather than durable jobs.
4. The operations job endpoint only inserts a row. It does not validate/dispatch job types or transition a job past `QUEUED`.
5. Health reports are not a centralized dependency check; queue/worker/Redis metrics are unavailable because there is no broker/worker system.
6. No controlled migrations exist. `create_all()` cannot safely evolve production schema.
7. Backups are SQLite-file-specific and use a hardcoded default source path; there is no scheduled retention, encryption, isolated restore test, or destructive restore workflow.
8. Deployment records are administrative metadata rather than an actual build/deploy/health verification/rollback process.
9. No real infrastructure metrics, structured log store, trace collection, or configurable threshold alert evaluator exists.
10. Selected Module 6 route protections and client-supplied reviewer/identity fields are not sufficient for securing deployment, environment, backup, and administrative controls.

## Docker/persistence compatibility risk

The backend image sets `WORKDIR /app`, copies `requirements.txt` and `app/`, and does not copy a `.env` file. Compose does not set `DATABASE_URL`; it mounts `opencrewbot_data` at `/app/data`. The default `PROJECT_ROOT` calculation is based on the source file's resolved path. In the image layout `/app/app/config.py`, that calculation points outside `/app`, so the default SQLite URL does not target `/app/data`. The mounted volume therefore is not demonstrably the active database location; the resolved default can also point to a directory the non-root `appuser` cannot create. This was identified from source inspection and not verified by a Compose run in Stage 1.

## Current Module 7 UI behavior

The Operations Center reads `/api/v1/ops/health`, backup listings, and the Module 6 security audit. It can request a backup and refresh. It does not currently display real worker or queue activity beyond the count of queued database rows, nor infrastructure CPU/memory/disk, deployment health, trace search, backup restore-test results, or automated alert state. The current `health.status` display should not be treated as a complete infrastructure health verdict.

## Test/deployment evidence

The checked-in CI workflow defines backend pytest and frontend test/build jobs. Stage 1 did not run tests or Docker Compose because the requested deliverable is an audit/design package and no infrastructure implementation was requested in this stage. Docker startup, persistent-volume mapping, backup restoration, job recovery, and production deployment have not been demonstrated by this audit.
