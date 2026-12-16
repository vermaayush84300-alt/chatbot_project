# Architecture — OpenCrewBot 2.0 (Module 1: Intelligent Chief of Staff)

## Overview
Module 1 implements the central planning, orchestration, validation, and human-approval layer of OpenCrewBot 2.0. It is decoupled from specialist execution so future modules (Module 2+) can consume approved `ExecutionPlan` records from SQLite without refactoring planning logic.

## Planning Pipeline
```text
User Instruction
       │
       ▼
InstructionParser (LLM structured JSON or explicit deterministic fallback)
       │
       ▼
GoalExtractor (main goal, domain, deliverables, success criteria)
       │
       ▼
TaskDecomposer (subtasks, capabilities, inputs/outputs, prerequisites)
       │
       ▼
AgentSelector (capability + task-type + availability + permission matching)
       │
       ▼
DependencyManager (NetworkX DiGraph: cycle check, topological sort, parallel layers)
       │
       ▼
PlanValidator (schema, unique IDs, agent existence, DAG validity)
       │
       ▼
SQLite Persistence (planning_requests, execution_plans, tasks, dependencies)
       │
       ▼
Human Approval Workspace (edit, add/delete tasks, regenerate, approve/reject)
```

## Database Schema (SQLite + SQLAlchemy)
1. `agents`: Registered specialist agents, capabilities, task types, availability (`active` / `inactive` / `busy`), and permissions.
2. `planning_requests`: Raw user instructions, extracted NLU fields, constraints, priority, and deadline.
3. `execution_plans`: Plan summary, status (`plan_created`, `edited`, `approved`, `rejected`, `invalid`), execution order, parallel groups, blocked tasks, DAG validity, and planner mode.
4. `tasks`: Subtask descriptions, objectives, assigned agent, capability gap metadata, dependencies, priority, complexity, and status.
5. `dependencies`: Normalized upstream-to-downstream edges `(upstream_task_id, downstream_task_id)` per plan.
6. `approval_records`: Immutable audit log of human `approved` / `rejected` decisions, reviewer identity, comments, and timestamps.
