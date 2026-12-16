# Module 2 Security and Permissions

- **Approval Gate:** Unapproved Module 1 plans cannot initialize execution.
- **Tool Permissions:** Every tool invocation checks `tool_id in agent.allowed_tools`.
- **No Arbitrary Code Execution:** `DeveloperAgent` performs static planning only; `CalculatorTool` uses AST-based `safe_eval_math()` without `eval()`.
- **Path-Traversal Protection:** `FileReaderTool`, `DataAnalysisTool`, and `FileWriterTool` resolve paths strictly inside `data/` and `data/artifacts/{execution_id}/`.
- **Secret Redaction:** `sanitize_payload()` redacts `api_key`, `token`, `password`, `secret`, `authorization` before persisting `ToolCall` logs.
- **Context Isolation:** `ContextAndMessageManager` shares only upstream outputs from the same `execution_id`.
