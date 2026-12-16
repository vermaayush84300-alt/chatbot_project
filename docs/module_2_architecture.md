# OpenCrewBot 2.0 — Module 2 Architecture

## Overview
Module 2 is the Autonomous AI Workforce Execution and Coordination Engine. It receives human-approved plans from Module 1 (`Chief of Staff`) and executes them through a modular, testable pipeline:

1. **Plan Integration (`PlanIntegrationAdapter`):** Validates plan existence, `approved` status, `dag_valid`, approval audit record, and duplicate-execution guard.
2. **Execution Orchestrator (`ExecutionEngine`):** Manages session lifecycle (`CREATED -> INITIALIZING -> READY -> RUNNING -> COMPLETED/PARTIALLY_COMPLETED/FAILED/CANCELLED`), concurrency semaphore, and pause/resume/cancel controls.
3. **Task Scheduler (`TaskScheduler`):** Dependency-aware, priority-ordered (`urgent > high > medium > low`) scheduling with duplicate-run locking and upstream failure propagation (`BLOCKED`).
4. **Agent Runtime & Factory (`BaseAgent`, `AgentFactory`, `AgentRegistryAdapter`):** Initializes 15 specialist agents with isolated `AgentContext` and authorized tools.
5. **Tool Ecosystem (`ToolRegistry`, `ToolExecutor`):** Permission-checked, timeout-bounded, sanitized-audit tool execution.
6. **Communication & Memory (`ContextAndMessageManager`):** Bounded (`MAX_MESSAGES_PER_EXECUTION = 200`), execution-scoped structured messaging.
7. **Validation, Evidence & Reports (`OutputValidator`, `ReportService`):** Deterministic + schema validation before `COMPLETED`, evidence/artifact tracking, and consolidated `ExecutionReportOut`.
