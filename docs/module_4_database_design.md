# Module 4 Database Design

Additive SQLAlchemy tables in `opencrewbot_m1.db`:
- `integration_instances` (integration_id, provider, display_name, category, auth_type, connection_status, health_status, enabled, config_json)
- `integration_credentials` (credential_id, integration_id, masked_hint, encrypted_payload, created_at)
- `external_actions` (action_id, idempotency_key, execution_id, task_id, agent_id, integration_id, operation_id, params_json, risk_level, status, external_resource_id, result_json, error_message)
- `action_approvals` (approval_id, action_id, agent_id, integration_id, operation_id, params_hash, risk_level, reason, status, reviewer, decided_at, expires_at)
- `webhook_endpoints` (webhook_id, name, target_url, secret_hash, events_json, enabled)
- `integration_audit_logs` (id, action_id, agent_id, integration_id, operation_id, allowed, detail, created_at)
