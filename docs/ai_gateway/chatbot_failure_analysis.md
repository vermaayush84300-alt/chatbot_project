# Chatbot failure analysis

## Confirmed root cause

The agent chat handler in `frontend/app/page.tsx` called `generatePlan()` with an instruction prefixed by the selected agent name. It then displayed the generated plan ID, task count, and summary as the agent's response. It never called a conversational model endpoint, never sent prior turns, and never received a free-form answer. This matches the screenshots: each chat shows a plan-creation summary, and the same planning/fallback behavior is used regardless of the selected specialist.

The backend had provider adapters for structured JSON used by planning, but no ordinary text chat method or agent chat route. In the inspected runtime, `LLM_PROVIDER` resolved to `fallback`; no credentials or configured endpoint were present. Therefore, after repairing the wiring, an actual model answer cannot be produced until the operator configures a live provider. The UI now displays the backend's safe configuration error instead of substituting a generated placeholder.

## Workflow DAG selection

The DAG plan selector already requested the selected plan from `/api/chief-of-staff/plans/{plan_id}` and keyed React Flow by plan ID. Task nodes themselves had no click behavior or detail view, so selecting a task could not expose task-specific output. The repair adds a selection detail panel sourced from the clicked task, including its objective, agent, output, dependencies, and validation criteria. The selected plan goal and task count are also shown in the graph header.

## Other checks

- Backend route and frontend chat request: missing before repair; added as `POST /api/v1/chat/agents/{agent_id}`.
- Conversation history: now included in the request, limited to the latest 12 turns; persistent conversation storage is not yet implemented.
- Provider authentication/endpoint/model errors: normalized to safe categories and user-facing messages; no internal traceback or key is returned.
- CORS: local frontend origins are configured in backend settings; this was not the cause of the chat behavior shown.
- Live provider connectivity: not tested because no provider was configured. No paid or external request was attempted.
