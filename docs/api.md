# API Reference — Chief of Staff (`/api/chief-of-staff`)

Base URL: `http://127.0.0.1:8000`
Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/chief-of-staff/health` | Backend health, SQLite connection, plan/agent counts, LLM status, TaskBench status |
| `POST` | `/api/chief-of-staff/plan` | Generate a structured, DAG-validated execution plan from natural language |
| `GET` | `/api/chief-of-staff/plans` | List persisted execution plans (history) |
| `GET` | `/api/chief-of-staff/plans/{plan_id}` | Retrieve full plan details, tasks, dependencies, and approval history |
| `PUT` | `/api/chief-of-staff/plans/{plan_id}` | Edit tasks/goal/priority/dependencies, re-validate DAG, or regenerate plan |
| `POST` | `/api/chief-of-staff/plans/{plan_id}/approve` | Re-validate DAG and record human approval |
| `POST` | `/api/chief-of-staff/plans/{plan_id}/reject` | Record human rejection with required reason |
| `GET` | `/api/chief-of-staff/agents` | Retrieve all agents with capabilities, availability, and assigned task counts |
| `POST` | `/api/chief-of-staff/agents` | Register a new planning agent in SQLite |
| `PATCH` | `/api/chief-of-staff/agents/{agent_id}` | Update agent details or availability (`active`, `inactive`, `busy`) |
| `GET` | `/api/chief-of-staff/datasets/summary` | Retrieve TaskBench processed summary and evaluation dataset metadata |
