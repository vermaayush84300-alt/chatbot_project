# Module 3 Security and Governance

- **Visibility Scopes:** `PRIVATE_USER`, `PRIVATE_AGENT`, `EXECUTION`, `PROJECT`, `ORGANIZATION`.
- **Access Control:** Every retrieval and read checks caller `agent_id` / `user_id` / `execution_id` against `visibility_scope` and logs denied attempts in `memory_access_logs`.
- **Secret Redaction:** Ingestion strips `api_key`, `token`, `password`, `secret`, `authorization` before storage.
- **Prompt Injection Defense:** Retrieved memories are wrapped as untrusted data (`[MEMORY_CONTEXT - UNTRUSTED DATA]`) and stripped of instruction-override patterns; they never grant permissions or override system policies.
- **Retention & Deletion:** Supports `expires_at` archival/expiration and user-controlled deletion.
