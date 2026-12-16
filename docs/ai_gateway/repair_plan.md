# AI chat repair plan and delivered scope

## Delivered

1. Added a general text generation method to the existing LLM service, using provider-specific request/response parsing for the already supported OpenAI, OpenAI-compatible, Ollama, Anthropic, and Gemini settings.
2. Added normalized safe error categories for missing credentials, invalid credentials, unknown models/endpoints, rate limits, invalid requests, timeouts, network failures, and malformed responses.
3. Added a role-specific agent chat endpoint using the registered agent description, capabilities, and supported task types. It accepts bounded multi-turn history and returns the provider/model/request timing from the actual configured gateway.
4. Rewired the frontend agent chat away from plan generation. It sends recent conversation history, shows actual provider/model metadata, displays clear errors and a loading state, and ignores late responses from an agent selection that has changed.
5. Made DAG node selection show that task's specific details, and added plan-specific context to the DAG heading.
6. Added mocked adapter/route tests. No fake response path was added.

## Operator configuration required for live answers

The inspected runtime is in fallback mode with no configured live credential or local endpoint. Configure one existing provider in `backend/.env` using `LLM_PROVIDER`, `LLM_MODEL`, and the appropriate secret/base URL. For example, OpenAI uses `LLM_PROVIDER=openai` and `LLM_API_KEY=...`; Ollama uses `LLM_PROVIDER=ollama`, `LLM_MODEL=<installed-model>`, and an optional `LLM_BASE_URL`. Keep the secret local and do not commit `.env`. Restart the backend after changing configuration.

The chat endpoint then returns the actual provider and model, or a categorized error. A live provider test remains blocked until credentials or a reachable local endpoint are supplied.

## Not included in this repair increment

Conversation database persistence and user/org isolation, provider/model selectors, streaming/cancellation, dynamic model discovery, web/document tools, fallback routing, usage/cost accounting beyond provider-reported chat usage, and a provider health-management UI are not implemented. The current application has no authenticated chat identity to safely scope persistent conversation history, so this increment does not create an unowned cross-user conversation store.
