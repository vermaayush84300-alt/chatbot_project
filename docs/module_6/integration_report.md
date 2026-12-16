# Module 6 integration report — Stage 1

## Module 1 — Chief of Staff planning

**Existing:** FastAPI planning routes and SQLAlchemy plan/task/agent/approval records. `ApprovalService` validates plans and persists a reviewer string/comment. Agent registry records include descriptive permission strings used during agent selection.

**Reuse:** Plan IDs, task IDs, agent registry, planning validation, and approval records.

**Gap/risk:** No authenticated actor or organization/project ownership is attached to plans or approval records. Agent permissions currently help select agents but are not a central authorization boundary. Agent creation/update endpoints are protected only by an optional shared API key when configured.

**Integration direction:** Resolve plan ownership and actor from trusted context; call shared authorization before read/edit/approve; record policy and authenticated approval references while preserving plan validation.

## Module 2 — Execution and tools

**Existing:** `ToolRegistry` enumerates controlled tools. `ToolExecutor.invoke()` checks a passed `allowed_tools` tuple and stores a `ToolCall` row with sanitized input, result summary, status and timing. Tool metadata declares required permissions. Execution has approval records for sensitive actions and execution event history.

**Reuse:** Tool registry/executor, metadata, task/execution IDs, tool-call audit trail, approval state machine, and execution state model.

**Gap/risk:** `allowed_tools` is supplied to the executor rather than resolved from a trusted, versioned agent profile at the enforcement point. Tool metadata's `required_permissions` are not checked in the shown executor wrapper. Existing execution and artifact rows have no common organization ownership field. Audit redaction only sanitizes keys from tool input; output/error details also need review for secrets/personal data.

**Integration direction:** Use an execution-scoped security context; reauthorize every tool call against agent profile, resource scope and policy; route high-risk calls through existing approval, bind approval to exact parameters, and emit minimized Module 6 evidence.

## Module 3 — Memory

**Existing:** Memory records have visibility scopes, owner user/agent and execution references; service access checks log decisions to `MemoryAccessLog`. Memory service includes secret redaction and limited suspicious-instruction patterns.

**Reuse:** Visibility model, access-check service and memory access log.

**Gap/risk:** The service receives `caller_user_id`/`caller_agent_id` values as method arguments, so callers must ensure these are verified and cannot substitute them. No common organization ownership/classification/retention policy exists. Pattern matching is not comprehensive prompt-injection defense.

**Integration direction:** Supply caller context from the authenticated request/execution, check organization/project ownership as well as memory visibility, classify restricted memory, and keep retrieved content explicitly untrusted.

## Module 4 — Integrations and credentials

**Existing:** Integration models include integration instances, credentials, external actions, action approvals, webhooks and integration audit logs. Service checks agent permissions and operation risk, queues approval for risky operations, uses a parameter hash to detect changed parameters, and verifies webhook signatures with HMAC.

**Reuse:** Connector/provider registry, operation risk classification, action/approval records, parameter digest, integration audit and webhook-signature logic.

**Gap/risk:** Local credential storage is reversible base64 in `IntegrationCredential.encoded_secret`; the service decodes it for use. Integration records do not show organization ownership. Approval reviewer is a user-supplied string and endpoint authorization relies on the optional shared API key. Do not treat the local encoding as encryption or a production vault.

**Integration direction:** Keep Module 4 as credential source of truth; add a `SecretsProvider`/vault adapter and central authorization hooks. Preserve connector contracts and approval parameter binding, but bind approval to authenticated reviewer identity and tenant scope.

## Module 5 — Evaluation and improvement governance

**Existing:** Evaluation service computes metrics from persisted execution/task/tool-call records, provides feedback, benchmarks, prompt versions, experiments and improvement recommendations with approval/deployment/rollback records. A shared `EvidenceRecord` and `EvidenceService` are already used to collect Module 1–4 operation evidence.

**Reuse:** Evidence schema/service, evaluation API/service, recommendation approval and deployment rollback.

**Gap/risk:** Evidence model includes module/component/execution/task/agent/action/event/outcome/validation/correlation/metadata, but does not include authorization decision, policy version, approval reference, risk classification, incident reference or configuration version as first-class fields. Evidence metadata is generic JSON and is not tenant-filtered by a Module 6 policy. Some evaluation content includes free-form feedback/errors, so exposure to an evaluation consumer needs classification and minimization.

**Integration direction:** Extend or version the shared evidence contract with security decision references. Module 5 should receive only policy-approved, minimized evidence; never forward secrets or restricted raw content. Module 6 should expose measurable events, not invented aggregate scores.

## Frontend and API composition

The current Next.js app uses an API helper with no session token attachment and has navigation sections for the existing operations hub, agents, memory, integrations, approvals and evaluation/operations views. No security/governance center, authenticated user context, or organization selector was found. The frontend can add views later but cannot enforce access.

## Persistence and migration compatibility

The backend registers all model modules and runs `Base.metadata.create_all()` at startup. This creates absent tables but does not migrate existing tables. Default storage is local SQLite. Existing Module 1–5 tables generally lack consistent `org_id`/project ownership, and most IDs are not tenant-composite. Before adding tenant-scoped ownership or foreign keys, define migration and legacy-record ownership treatment. Preserve existing API routes and response shapes where practical; route identity should move from request-supplied strings to trusted context through a deliberate compatibility plan.

## No duplication recommended

- Do not add a parallel credential vault; govern Module 4's existing credential records with a provider adapter.
- Do not replace plan, execution, integration or improvement approvals; standardize references and add centralized policy checks around them.
- Do not create a second evidence store; extend the existing shared evidence contract/service with privacy-safe security references.
- Do not rebuild the agent registry or tool registry; strengthen their enforcement contracts.
