# Module 7 implementation plan — Stage 1

This is the proposed sequence from the infrastructure audit. The pasted request limits this task to Stage 1; none of the implementation stages below are started in this pass.

## Stage 1 — Project audit

Completed by this document set: architecture, existing components, execution paths, Docker/CI, gaps, and compatibility risks recorded from source inspection.

## Stage 2 — Contracts and design review

- Confirm supported deployment environments and database targets.
- Decide whether SQLite remains a supported single-process development option and what production database is supported.
- Choose a durable broker/worker approach only after validating dependency, operations, delivery, visibility and failure behavior against the Module 2 execution state machine.
- Define typed job envelopes, idempotency, retry eligibility, unknown external outcome behavior, worker lease/heartbeat, and correlation fields.
- Define authorization for ops endpoints using the repaired Module 6 trusted actor and policy boundaries.
- Define migration, outbox, backup encryption/storage, and deployment executor ownership.

## Stage 3 — Runtime/configuration foundations

- Make environment modes explicit and validated at startup.
- Fix the container SQLite/data path or configure a supported external DB explicitly; ensure the named volume maps to the active data directory.
- Add migration framework/baseline with safe existing-data handling.
- Improve container readiness and graceful shutdown while preserving existing API behavior.

## Stage 4 — Durable job dispatch and worker

- Build the queue adapter and transactional dispatch protocol.
- Add worker process lifecycle, heartbeat, bounded concurrency, graceful shutdown, leases and stale-job recovery.
- Start with Module 2 execution dispatch because execution sessions/tasks already have persistent state and IDs.
- Add retry and timeout transitions, idempotency, cancellation, and safe unknown-outcome handling.
- Extend to Modules 3–5 only through their existing domain services and only after tests prove state consistency.

## Stage 5 — Operations data and telemetry

- Add liveness, readiness and individual service probes based on actual checks.
- Add structured JSON logs outside development, redaction, correlation propagation and trace-compatible context.
- Add request/job/worker/database/provider metrics with documented source; leave unsupported host metrics unavailable.
- Add threshold-based alerts with deduplication and history.

## Stage 6 — Database operations and recovery

- Add migration history/validation/run APIs or operator commands with authorization.
- Implement consistent backup metadata and checksum verification, storage permissions and retention.
- Add isolated restore-test procedure and persist actual result; never mark restore as proven from checksum alone.
- Add explicit, approved restore procedure with preflight/rollback protections.

## Stage 7 — Deployment controls

- Connect to the repository's CI artifact and deployment provider (to be selected/confirmed); do not synthesize deployment success from a database insert.
- Persist build/version/environment and approval references.
- Gate staging and production transitions, verify post-deploy health and record real rollback results.
- Keep Module 5 improvement approval and Module 6 security authorization in the decision path.

## Stage 8 — Operations Center

- Add service health, workers, queues, logs/traces, alerts, backups, and deployment screens only as their APIs become real.
- Show measurement timestamp and unavailable states; do not fill gaps with zeros that imply observed health.
- Add loading/error/empty states and confirmations for authorized sensitive operations.

## Stage 9 — Compatibility and verification

- Unit test job transitions, retry policy, heartbeat freshness, health aggregation, config validation, and log redaction.
- Integration test database+boker+worker using isolated dependencies.
- Run Docker Compose smoke, job recovery, service outage reporting, backup verification and isolated restore tests.
- Test that Module 6 denies unauthorized operations and that Modules 1–6 existing tests pass.
- Report mock tests separately from real infrastructure tests; do not report a provider or deployment as healthy without a real probe.

## Risks to resolve before Stage 2 design is finalized

1. Existing ops queue table is not a queue consumer or dispatch protocol.
2. Module 2's in-process task and thread scheduling is not crash durable.
3. SQLite default path and Docker data volume are not aligned by current configuration.
4. Schema management has no migration tool.
5. Current ops APIs/dashboard can imply health/verification/deployment states that are not backed by actual infrastructure checks.
6. Module 6 authentication is not a dependable administrative authorization boundary yet.

No Stage 2 implementation should begin until database path, migration, broker, deployment target, and Module 6 enforcement dependencies are explicitly incorporated into the design.
