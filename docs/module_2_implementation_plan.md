# OpenCrewBot 2.0 — Module 2 Implementation Plan
## Autonomous Multi-Agent Execution Engine

---

## 1. Existing Module 1 Architecture Audit

An inspection of `C:\Users\verma\OpenCrewBot-2.0` confirms the following verified Module 1 components:

- **API Layer (`backend/app/api/chief_of_staff.py`):** Exposes `/api/chief-of-staff/{health,plan,plans,plans/{plan_id},plans/{plan_id}/approve,plans/{plan_id}/reject,agents,datasets/summary}` with optional `X-API-Key` write protection.
- **Planning Pipeline (`backend/app/core/`):** `InstructionParser` -> `GoalExtractor` -> `TaskDecomposer` -> `AgentSelector` -> `DependencyManager` (NetworkX `DiGraph`) -> `PlanValidator` -> `PlanningEngine`.
- **Agent Registry (`backend/app/agents/registry.py` & `configurations/*.json`):** 8 default planning agents (`chief_of_staff`, `market_researcher`, `competitor_analyst`, `financial_analyst`, `marketing_strategist`, `data_analyst`, `developer_agent`, `report_writer`) plus SQLite-persisted dynamic agents (`agents` table).
- **Database (`backend/app/database/db.py`, `models/planning.py`, `crud.py`):** SQLite (`opencrewbot_m1.db`) via SQLAlchemy 2.x with 6 tables: `agents`, `planning_requests`, `execution_plans`, `tasks`, `dependencies`, `approval_records`.
- **Frontend (`frontend/`):** Next.js 14 + React 18 + TypeScript + Tailwind CSS + ReactFlow, with dark charcoal sidebar (`Sidebar.tsx`) and light neutral workspace (`DashboardView.tsx`, `WorkspaceView.tsx`, `WorkflowGraph.tsx`, `ApprovalWorkspace.tsx`, `AgentRegistryView.tsx`, `HistoryView.tsx`).
- **Identified Module 1 Integration Gaps / Limitations:**
  1. `ExecutionPlanRecord` does not currently store an explicit integer `plan_version` or content hash; Module 2 will compute a deterministic plan snapshot hash/version from `(plan_id, updated_at, tasks_json)` at approval time to detect post-approval modifications.
  2. Module 1 `TaskRecord` uses `task_id` (e.g., `T1`, `T2`) scoped per `plan_id`. Module 2 will map each `(plan_id, task_id)` to a globally unique `execution_task_id` while preserving `plan_task_id` for traceability.
  3. Module 1 `AgentRegistry` is planning-focused; Module 2 will wrap it via `AgentRegistryAdapter` to resolve runtime specialist agent classes and tool permissions without duplicating the registry.

---

## 2. Module 2 Architecture

Module 2 sits downstream of Module 1's approval gate:

```text
Module 1 Approved Plan (status == "approved", dag_valid == True)
       │
       ▼
PlanIntegrationAdapter (verifies approval, version, DAG, agents)
       │
       ▼
ExecutionSessionManager (CREATED -> INITIALIZING -> READY -> RUNNING -> COMPLETED/PARTIAL/FAILED/CANCELLED)
       │
       ▼
Asyncio TaskScheduler (dependency-aware, priority-ordered, max_concurrency, task locking)
       │
       ├──► AgentFactory & AgentRuntime (BaseAgent lifecycle + context isolation)
       │         │
       │         ▼
       │    ToolExecutor & ToolRegistry (permission-checked, timeout, sanitized audit log)
       │
       ├──► MessageRouter (structured agent-to-agent messages, depth/budget limits)
       │
       └──► OutputValidator & RecoveryManager (schema/evidence checks, retries, backoff, escalation)
       │
       ▼
EventManager (persistent ExecutionEvent log + WebSocket /stream replay)
       │
       ▼
ArtifactManager & ReportService (safe data/artifacts/ storage + consolidated ExecutionReport)
```

All Module 2 code will live under `backend/app/execution/` so Module 1 remains untouched and backward-compatible.

---

## 3. Integration Requirements

- **Strict Approval Gate:** `POST /api/executions/from-plan/{plan_id}` must reject any plan that does not exist (`404`), is not `approved` (`409`), has `dag_valid == False` (`422`), or has been modified after its latest `approved` record (`409`).
- **Duplicate Execution Guard:** Prevent launching duplicate active (`CREATED`, `INITIALIZING`, `READY`, `RUNNING`, `PAUSED`, `WAITING_FOR_APPROVAL`) executions for the same `plan_id` unless explicitly permitted.
- **Registry Reuse:** `AgentRegistryAdapter` reads from Module 1's `agents` SQLite table and maps `agent_id` to Module 2 specialist agent implementations.

---

## 4. Required Database Changes

All changes are **additive** via `Base.metadata.create_all(bind=engine)` on existing `opencrewbot_m1.db` (no destructive drops, no Module 1 record deletion):
- `execution_sessions`
- `execution_tasks`
- `agent_runs`
- `tool_calls`
- `agent_messages`
- `execution_events`
- `task_artifacts`
- `execution_results`
- `execution_approvals`
- `execution_metrics`

---

## 5. New Backend Services & APIs

- **Services:** `ExecutionService`, `TaskService`, `AgentService`, `ReportService`
- **API Routers mounted in `app/main.py`:**
  - `execution_routes.py`: `/api/executions/from-plan/{plan_id}`, `/api/executions`, `/api/executions/{execution_id}`, `/start`, `/pause`, `/resume`, `/cancel`
  - `task_routes.py`: `/api/executions/{execution_id}/tasks`, `/{task_id}`, `/{task_id}/retry`, `/{task_id}/approve`, `/{task_id}/reject`
  - `agent_routes.py`: `/api/executions/{execution_id}/agents`, `/{agent_id}`, `/api/agents/available`
  - `tool_routes.py`: `/api/tools`, `/api/tools/{tool_id}`, `/api/executions/{execution_id}/tool-calls`
  - `event_routes.py`: `GET /api/executions/{execution_id}/events`, `WebSocket /api/executions/{execution_id}/stream`
  - `artifact_routes.py` & `report_routes.py`: `/api/executions/{execution_id}/artifacts`, `/api/artifacts/{artifact_id}`, `/download`, `/api/executions/{execution_id}/report`, `/report/regenerate`

---

## 6. New Frontend Functionality

Extend the existing Next.js app (`frontend/`) while preserving the dark-sidebar / light-workspace design system:
- Sidebar navigation link to **Executions** (`/execution`), **Agent Monitor** (`/agents`), and **Execution Reports** (`/reports`), plus live execution detail page (`/execution/[execution_id]`).
- Execution Launch from approved Module 1 plans, Task Board (Pending, Ready, Running, Waiting for Approval, Completed, Failed, Blocked), Live DAG Visualizer, Tool Activity Viewer, Agent Communication Viewer, Artifact Workspace, Human Approval Center, Analytics, and Execution Report viewer/exporter.

---

## 7. External Dependencies & Security Requirements

- **Dependencies:** Zero heavy external brokers (no Celery/Redis). Uses Python `asyncio`, `httpx`, `networkx`, `pandas`, `sqlalchemy`, `pydantic`, `fastapi`.
- **Security:** Conservative default approval policy for sensitive actions; no `eval()`; no arbitrary shell execution; path-traversal protection for `data/artifacts/`; sanitized tool logs (no secrets); execution-scoped context isolation.

---

## 8. Testing Strategy & Milestones

- **Testing:** Unit tests (state machine, scheduler, BaseAgent, tools, validation, recovery), Integration tests (Module 1 approved plan -> Module 2 execution -> restart recovery), API tests, Failure tests, and Frontend tests. All external LLM/search calls mocked in tests.
- **Milestones:** Stages 1 through 15 executed sequentially with verification after each stage.
