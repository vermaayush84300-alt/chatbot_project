# Architecture map — current state (Stage 1)

## Runtime topology observed

```mermaid
flowchart LR
  Browser[Next.js / React UI] -->|HTTP JSON| API[FastAPI application]
  API --> Planning[Module 1 planning and approval]
  API --> Exec[Module 2 execution engine]
  API --> Memory[Module 3 memory]
  API --> Integrations[Module 4 connectors and actions]
  API --> Evaluation[Module 5 evaluation]
  API --> Governance[Module 6 governance primitives]
  API --> Ops[Module 7 operations API]
  Planning --> DB[(SQLAlchemy database\nSQLite by default)]
  Exec --> DB
  Memory --> DB
  Integrations --> DB
  Evaluation --> DB
  Governance --> DB
  Ops --> DB
  Planning --> LLM[LLM provider adapter\nor deterministic fallback]
  Chat[Agent chat endpoint] --> LLM
  Exec --> Tools[Execution tool registry]
  Exec --> Memory
  Exec --> Integrations
  Exec --> Evidence[Shared evidence records]
  Planning --> Evidence
  Memory --> Evidence
  Integrations --> Evidence
  Evaluation --> Evidence
  Compose[Docker Compose] -. defines .-> API
  Compose -. defines .-> Browser
```

## Boundaries and current coupling

- One FastAPI process mounts all module routers; SQLAlchemy models share one metadata registry and database engine.
- Module 1 owns plans and approval; Module 2 adapts approved plans into execution sessions/tasks and owns runtime state/events/artifacts.
- Modules 3–5 are reachable through separate API/service packages but execute work in the API process/request path.
- Module 4 connector actions and Module 6 governance primitives exist, but consistent central identity/policy enforcement across module boundaries is absent.
- Module 5 and operations can record recommendation/deployment/job metadata; these records do not themselves dispatch a worker or change a live deployment.
- Shared evidence contracts provide module/component/event/outcome fields and deduplication; evidence is currently a cross-cutting persistence seam rather than an event bus.
- Docker Compose contains only backend and frontend. It does not define separate persistence, broker, worker, or telemetry services.

## Persistence and lifecycle

`backend/app/database/db.py` imports all module models and calls `Base.metadata.create_all()` during FastAPI lifespan startup. This creates absent tables but does not migrate existing schemas. SQLite is the default, while `database_url` can be overridden. No Alembic migration configuration was found. `backend/app/config.py` derives paths from `PROJECT_ROOT`; in the Docker copy layout this path differs from the `/app/data` volume target, creating a persistence/writability risk that needs a controlled runtime check in a later stage.

## Desired contract boundaries for Stage 2 design

These are design work items, not implemented contracts yet:

1. Authenticated principal and tenant context propagated from the API boundary.
2. Versioned plan, execution, job, action, approval, and evidence contracts with stable IDs and correlation IDs.
3. Module 1 emits an approved/versioned plan; Module 2 accepts only the approved plan version and records execution linkage.
4. Durable jobs have explicit type, schema version, idempotency key, state transitions, lease, attempts, cancellation, and terminal result.
5. External actions carry an authorization decision and approval reference; connectors record provider request and verified result without persisting secrets in evidence.
6. Database schema evolution uses ordered migrations and an explicit backup/rollback procedure.
7. Evidence references inputs/outputs and observed validation; it never stores chain-of-thought or credentials.
