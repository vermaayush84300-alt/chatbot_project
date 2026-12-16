# Module 2 Security & Permission Model

## Threat Model & Controls
1. **Unapproved Plan Execution:** `PlanIntegrationAdapter` rejects any plan not in `approved` status or with `dag_valid == False`.
2. **Unauthorized Tool Access:** `ToolExecutor` enforces `tool_id in agent.allowed_tools` before execution; unauthorized calls are logged as errors and blocked.
3. **Unsafe Code / Shell Execution:** No arbitrary shell execution or `eval()` is permitted. `CalculatorTool` uses AST-based arithmetic evaluation (`safe_eval_math`). `DeveloperAgent` performs static planning only.
4. **Path Traversal & Unbounded Files:** `FileReaderTool`, `DataAnalysisTool`, and `FileWriterTool` resolve paths strictly inside `data/` and `data/artifacts/{execution_id}/` with 256 KB read / 1 MB write limits.
5. **Credential & Secret Hygiene:** `sanitize_payload()` redacts keys matching `api_key`, `token`, `password`, `secret`, `authorization` before persisting `ToolCall` records.
6. **Execution-Scoped Context Isolation:** `ContextAndMessageManager` shares only upstream dependency outputs from the same `execution_id` and enforces `MAX_MESSAGES_PER_EXECUTION = 200`.
