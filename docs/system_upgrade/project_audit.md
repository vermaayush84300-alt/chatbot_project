# OpenCrewBot 2.0 — Complete Project Audit (Stage 1)

**Scope and method:** Read-only inspection of repository source, configuration, tests, and existing module documentation on 2026-12-16. This is a code/configuration audit, not a penetration test or production deployment validation. No source code was changed and tests/containers were not run in this stage, as the supplied master prompt says to stop after the audit.

## Executive summary

OpenCrewBot is an existing Python/FastAPI + SQLAlchemy backend and Next.js/React/TypeScript frontend. It has meaningful foundations for planning, dependency graphs, approvals, agent execution, memory, integrations, evaluation, evidence, governance, and operations. These are implemented as code and persistence models rather than just static pages.

The main gap is the distance between an available API/UI surface and a durable, identity-protected production capability. The default deployment is SQLite plus two containers, with no migration system or external job broker/worker. Execution and other long operations run in API processes or synchronously. The governance package has authentication primitives, but they are not applied as a shared identity and authorization boundary. Several integrations are simulated/local connector behavior; credential storage is reversible Base64. The operations module records jobs/deployments and checksum-verifies backups, but does not execute jobs/deployments or restore-test backups. Thus it is fair to describe the project as a working modular prototype with test coverage and visible frontend integration, not yet a production-ready autonomous workforce.

## Technology and repository

| Layer | Observed stack |
|---|---|
| API | Python 3.11, FastAPI, Pydantic Settings, Uvicorn, synchronous SQLAlchemy ORM |
| Persistence | SQLite by default; SQLAlchemy models; `Base.metadata.create_all()` at startup; configurable URL |
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS, ReactFlow |
| AI | Provider adapter in `backend/app/services/llm_service.py` for OpenAI-compatible, Ollama, Anthropic and Gemini paths; deterministic fallback in planning; provider is environment-configured |
| Tests/CI | pytest backend suite, Node test runner frontend contract test; GitHub Actions runs pytest and frontend test/build |
| Containers | Backend and frontend Dockerfiles and root Compose file; Compose has no database, broker, or worker service |

The checked-out project folder is not an independent Git root in the current environment: Git resolves the root to `C:/Users/verma`. This is a repository/workspace hygiene concern because ordinary Git status scans outside this project. Do not stage, commit, or clean files until repository ownership and the intended Git root are corrected or clarified.

## Module-by-module audit

### Module 1 — Planning

**Present:** Natural-language parsing and goal extraction with explicit LLM/fallback behavior, task decomposition, persistent agent registry, capability matching, NetworkX DAG validation/topological ordering, plan edits, persisted plans and approval records. The ReactFlow graph and planning/approval views consume backend APIs.

**Gaps/risks:** Optional `API_ACCESS_TOKEN` guards selected write routes only, and is permissive when unset. Plans/read endpoints are not identity or tenant scoped. Reviewer names are client supplied. Version/history requirements and cross-module policy enforcement need consolidation. Existing behavior and test coverage are documented in `docs/module_1.md`, `docs/module_2_*` and backend tests.

### Module 2 — Execution

**Present:** Persisted execution sessions/tasks/events/tool calls/artifacts, a state machine, dependency-aware scheduler, specialist agents, tools, approval records, reports, retry/pause/resume/cancel APIs, execution UI and integration tests.

**Gaps/risks:** Execution is launched with in-process `asyncio.create_task()` and uses an in-process semaphore plus `asyncio.to_thread()` for synchronous work. There is no durable worker dispatch/lease/recovery service. Process restart can interrupt active work. Tool allowlists and local permission checks are not a substitute for trusted central authorization. “Resume” behavior after an actual process crash is not established by source inspection.

### Module 3 — Memory

**Present:** Persisted memory records, retrieval/search, vector-store abstraction, knowledge entities/relationships, audit/access records, review flows, ingestion-job records and UI.

**Gaps/risks:** Ingestion/consolidation runs synchronously from API routes; job records do not establish a background consumer. The default vector-store implementation and database search should be treated as prototype/local retrieval unless a configured production vector backend is demonstrated. Search and read APIs are not consistently bound to authenticated tenant identity; visibility checks are local behavior, not a global query boundary.

### Module 4 — Integrations and external actions

**Present:** Integration/provider abstractions, integration/action/webhook models and APIs, approvals tied to action parameters, idempotency records, audit events, UI.

**Gaps/risks:** Existing connector implementations are limited/local and do not prove external production integrations are connected. Credentials are Base64 encoded in the database, not encrypted. Selected write operations use optional API-key protection, while reads and approval identity are not consistently principal-bound. Webhook delivery, retry/reconciliation, credential rotation, and real-action verification require implementation evidence.

### Module 5 — Evaluation and improvement

**Present:** Feedback, evaluation/failure, benchmark/run, prompt version, experiment, recommendation, deployment/rollback models; evaluation APIs/services and UI; shared evidence records; dataset fixtures and evaluation tests.

**Gaps/risks:** Evaluation operations run synchronously. The existence of benchmark/evaluation schemas and seeded datasets does not prove statistically valid model evaluation or safe autonomous improvement. Recommendations/deployment metadata must remain distinct from live model/prompt promotion until reproducible comparisons, approval, staged rollout, and rollback are enforced. Need inspect the precise benchmark calculations and ensure evidence links to actual operational outcomes in Stage 2/5.

### Module 6 — Governance/security

**Present:** User/session, organization/member, incident, audit models; password hashing and opaque hashed session-token services; static role-permission map; policy decision and approval primitives; module-level audit records.

**Critical gaps:** Token verification is not wired into normal API dependencies. Registration accepts a caller-selected role, including privileged roles. Policy inputs trust caller-supplied actor and role. Organization ownership/membership endpoints accept caller-supplied IDs. Tenant scoping is not applied consistently to plans, executions, memories, integrations, artifacts, or evaluations. `API_ACCESS_TOKEN` is optional and not user/tenant authorization. Base64 credential handling and unauthenticated audit/incident reads are additional critical risks. Detailed findings are in `docs/module_6/existing_security_audit.md`.

### Module 7 — Infrastructure/operations

**Present:** Dockerfiles, Compose, health endpoints, backup/job/alert/deployment models and APIs, operations UI, CI workflow, SQLite backup/checksum code.

**Critical gaps:** No queue consumer/worker, DB migration tool, runtime metrics/tracing, actual deploy/rollback executor, or backup restore test. Jobs only persist as `QUEUED`; deployment rows are immediately marked `ACTIVE`. Health is a static “ok” plus counts. Compose's mounted `/app/data` is not demonstrably the configured SQLite location in the backend image; source path resolution suggests it can target outside `/app` and fail for the non-root user. Existing detailed audit: `docs/module_7/project_audit.md`.

### Chatbot/provider workflow

**Present:** Chat API and agent-specific prompt/context path, frontend chat controls, provider adapters and explicit unavailable-provider errors.

**Gaps/risks:** Real provider response depends on valid configured credentials, provider/model availability, and reachability. Existing prior inspection found runtime provider fallback due to absent provider credentials/configuration; the provider-backed flow therefore was not verified against a live provider. Do not report the chatbot as live AI-enabled in this environment until a real provider request succeeds.

## Existing tests and evidence

The repository includes unit and integration tests across planning, execution, memory, integrations, evaluation, evidence and chat gateway, plus frontend API contract tests. CI configuration invokes backend pytest and frontend tests/build. No test results are claimed by this Stage 1 audit: tests were not run here. Existing earlier session results recorded elsewhere are not a substitute for a fresh current-stage run.

## Immediate priorities

1. Establish a project-scoped Git root/worktree before any later implementation or staging.
2. Design shared authenticated identity, authorization, tenant/resource scoping and approval identity before broadening features.
3. Add schema migrations and explicitly configure persistent database location for local/container environments.
4. Define durable job contracts and worker ownership/recovery before claiming long-running/restart-safe execution.
5. Narrow or label operation surfaces whose current behavior is metadata-only; make health and backup status reflect verified operations.
6. Encrypt secrets with a supported secret-management boundary and prevent unauthorized credential access.
7. Verify real provider and integration flows only with explicit environment configuration and observable evidence.

See `module_status.md`, `architecture_map.md`, `risk_register.md` and `upgrade_plan.md` for structured follow-up.
