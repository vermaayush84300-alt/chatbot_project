# OpenCrewBot 2.0 — Module 4 Architecture

```text
Module 2 Agent Execution
       │
       ▼
Universal Agent Tool Adapter (discover_tools, validate_input)
       │
       ▼
Permission Engine (READ_ONLY / FILE_WRITE / EXTERNAL_SIDE_EFFECT / SENSITIVE_OPERATION)
       │
       ├──► Approval Required? ──► Human Approval Engine (PENDING -> APPROVED/REJECTED)
       │
       ▼
External Action Execution Engine (idempotency_key, timeout, UNKNOWN_OUTCOME guard)
       │
       ▼
Provider Connector (GitHub, DB, Custom REST [SSRF-checked], Google Workspace, Slack, Notion)
       │
       ▼
Audit Log + Module 3 Non-Sensitive Knowledge Ingestion
```
