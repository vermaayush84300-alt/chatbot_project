# Module 1 Specification & Acceptance Verification

## Module 1 Boundary
Module 1 implements **planning, agent selection, DAG validation, persistence, and human approval**.
- Approving a plan transitions its status to `approved` and records an audit entry in `approval_records`.
- Approving a plan does **not** execute specialist agents' work.
- Invalid or cyclic DAGs cannot be approved (`HTTP 422`).
- Tasks with no capable or active agent remain unassigned (`assigned_agent = null`) and set `human_intervention_required = true`.

## Configurable LLM & Deterministic Fallback
- Supported `LLM_PROVIDER` modes in `backend/.env`: `auto`, `openai`, `anthropic`, `gemini`, `ollama`, `openai_compatible`, `fallback`.
- When no API key / local endpoint is configured, or if a provider fails or returns invalid JSON, the planner automatically uses the deterministic fallback and transparently labels `planner_mode = "deterministic_fallback"` and `llm_provider = "fallback"`.
