# Module 7 architecture proposal — Stage 1

## Goals and boundaries

Module 7 should provide shared infrastructure contracts and operator visibility for Modules 1–6 without replacing their domain services or duplicating their persisted execution, integration, memory, evaluation, or security records. It should not become a separate application or a collection of manual status flags.

The current app is a single FastAPI deployment with SQLAlchemy persistence and a Next.js frontend. A first compatible deployment target is Docker Compose with the existing backend/frontend and, only when durable job dispatch is introduced, a broker and worker process. PostgreSQL and Kubernetes are not assumed by this proposal; neither is configured today.

## Proposed component boundaries

| Component | Responsibility | Existing source of truth/reuse |
| --- | --- | --- |
| Environment/configuration | Validate named environment, required settings and safe runtime defaults; provide secret references only | `app.config.Settings`; `.env.example` |
| Job contract and dispatcher | Validate type/payload, assign idempotency, persist state, enqueue durable reference | Existing `ExecutionSession`/`ExecutionTask`, `MemoryIngestionJob`, `ExternalAction`, evaluation records; `JobQueueRecord` only if extended to dispatch and recover safely |
| Worker runtime/registry | Register worker identity, queue subscriptions, heartbeat and active-job lease; report real state | New Module 7 worker service; no worker registry exists today |
| Queue adapter | Abstract broker, queue-specific dispatch, retry eligibility and dead-letter outcome | No broker exists today; avoid making the ops row table itself a broker |
| Database operations | DB readiness, migration inventory/execution controls, backup metadata/verification and isolated restore testing | Existing SQLAlchemy `engine` and `BackupRecord`; migration system must be added deliberately |
| Health/readiness | Liveness independent from DB; readiness reflects required dependencies; per-service probes include freshness | Existing module health endpoints and operations counts, after correcting static claims |
| Metrics/logging/tracing | Collect request/job/provider/DB outcomes with bounded labels, safe fields and correlation | Existing execution/evidence IDs; text logging baseline |
| Alerts | Evaluate measured conditions using configured thresholds and deduplicate by stable fingerprint | `AlertRecord` as a starting table, but extend lifecycle and evidence references |
| Deployment control | Record build/version/environment/approval/health/rollback references around external deployment workflow | `PlatformDeployment` and Module 5/6 approval foundations; no deploy executor exists |
| Operations API/UI | Read real backend state and expose authorized administrative actions | Existing `/api/v1/ops/*`, `OperationsCenterView`; authentication/policy enforcement must precede privileged controls |

## Proposed job flow

```mermaid
flowchart LR
  API[Module API] --> Contract[Validate typed job request]
  Contract --> Store[Persist domain state and job reference]
  Store --> Outbox[Transactional dispatch record]
  Outbox --> Broker[Durable queue adapter]
  Broker --> Worker[Worker with heartbeat and lease]
  Worker --> Domain[Existing Module 2–5 service]
  Domain --> Result[Persist result and terminal state]
  Worker --> Telemetry[Logs, metrics, trace and evidence]
  Result --> Telemetry
  Telemetry --> Ops[Health and Operations API]
```

Use the transactional outbox or an equivalent recoverable dispatch protocol so a committed job cannot be silently lost between database commit and broker publish. At-least-once delivery is the realistic baseline: job handlers need idempotency, and external actions with unknown outcomes must be reconciled rather than blindly retried. The infrastructure job record should reference domain IDs instead of copying large/private domain payloads.

## Job state and retry interface

Use one documented transition contract for PENDING/QUEUED/RUNNING/WAITING_APPROVAL/RETRY_PENDING/COMPLETED/FAILED/CANCELLED/TIMED_OUT, with terminal-state guards and persisted attempts. Each queued item should include job ID, type, schema version, domain reference, correlation ID, idempotency key, not-before/expiry, timeout/retry policy, environment, and state timestamps. Worker lease/heartbeat information is separate from job state. Automatic retry is allowed only for classified transient failures and idempotent operations.

## Health, telemetry and alerts

- `/live`: process responds; it should not depend on the database.
- `/ready`: only reports ready after required dependencies are actually reachable and initialized.
- `/services`: dependency-level state, last probe time, safe failure category, and freshness.
- Metrics: source and measurement method are explicit; unsupported container/host metrics are `NOT AVAILABLE`.
- Correlation: propagate request/execution/task/job/correlation IDs in logs and trace context; never include tokens, credentials, private reasoning, or unrestricted prompts.
- Alerts: derive from measured probes/counters against configured thresholds, deduplicate repeated conditions, and audit acknowledge/resolve actions.

## Database and backups

Keep the configured SQLAlchemy database as the production source of truth; do not add a second production database. Introduce versioned migrations before schema evolution. Backups must capture a consistent database snapshot, record size/checksum/state after a real successful operation, and be restored/tested in an isolated destination before being called restorable. Retention and encryption depend on deployment storage and key-management choices. Existing checksum verification is not a restore test.

## Deployment and security boundary

Module 7 should orchestrate an existing deployment mechanism rather than pretend that inserting a `PlatformDeployment` row deploys code. A production deployment requires a real build artifact, staging/production environment, authenticated approver, Module 6 authorization decision, pre/post health checks, and an auditable rollback action. Environment variables and secrets must never be returned from configuration APIs. Operational endpoints need the same fail-closed identity and authorization enforcement as other administrative APIs.

## Phased deployment shape

1. Correct and test local/container configuration and active database path.
2. Add environment validation and DB migration baseline.
3. Add durable queue interface/outbox plus one worker process; integrate incrementally, starting with Module 2 task dispatch.
4. Add memory/evaluation/integration job handlers with domain-specific idempotency and non-retry rules.
5. Add worker health, liveness/readiness/service probes, structured logs and metrics.
6. Add real alert evaluation, safe backup/restore tests, and deployment records around a real CI/CD process.
7. Extend Operations Center only for endpoints with measured, authorized behavior.

This architecture is a Stage 1 recommendation, not an implemented runtime guarantee.
