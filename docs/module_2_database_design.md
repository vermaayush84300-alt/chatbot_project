# Module 2 Database Design

All Module 2 tables are additive in `opencrewbot_m1.db` via SQLAlchemy `Base.metadata.create_all(bind=engine)`:

- `execution_sessions` (FK -> `execution_plans.plan_id`)
- `execution_tasks` (FK -> `execution_sessions.execution_id`)
- `agent_runs` (FK -> `execution_sessions.execution_id`, `execution_tasks.task_execution_id`)
- `tool_calls` (FK -> `execution_sessions.execution_id`)
- `agent_messages` (FK -> `execution_sessions.execution_id`)
- `execution_events` (FK -> `execution_sessions.execution_id`)
- `task_artifacts` (FK -> `execution_sessions.execution_id`)
- `execution_results` (FK -> `execution_sessions.execution_id`, unique)
- `execution_approvals` (FK -> `execution_sessions.execution_id`)
- `execution_metrics` (FK -> `execution_sessions.execution_id`, unique)
- `source_evidence` (FK -> `execution_sessions.execution_id`)
- `quality_reviews` (FK -> `execution_sessions.execution_id`)
- `execution_checkpoints` (FK -> `execution_sessions.execution_id`)
