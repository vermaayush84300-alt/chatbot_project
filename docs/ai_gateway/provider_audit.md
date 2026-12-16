# AI provider audit

## Inspected integration surface

- Configuration: `backend/app/config.py`, `backend/.env.example`.
- Provider adapter: `backend/app/services/llm_service.py`.
- Planning callers: `instruction_parser.py`, `task_decomposer.py`.
- Specialist runtime: `execution/specialized_agents/specialists.py`.
- Chat frontend: `frontend/app/page.tsx`; before repair it sent chat messages to plan generation.

## Discovered providers

| Provider | Adapter and endpoint | Authentication | Model source | Credential/config status in inspected runtime | Connection/real response test |
| --- | --- | --- | --- | --- | --- |
| OpenAI | OpenAI-compatible `/chat/completions`; structured request support already existed | Bearer API key | `LLM_MODEL` (default `gpt-4o-mini`) | Not configured in active runtime | Not tested; no credential available |
| OpenAI-compatible | Configured base URL + `/chat/completions` | Optional Bearer key | `LLM_MODEL` | Not selected in active runtime | Not tested |
| Ollama | `{base_url}/api/chat` | Local endpoint, no key in current adapter | `LLM_MODEL` | Not selected; no local endpoint test performed | Not tested |
| Anthropic | `https://api.anthropic.com/v1/messages` | `x-api-key` | `LLM_MODEL` | Not configured in active runtime | Not tested; no credential available |
| Gemini | Generative Language `generateContent` endpoint | API key query parameter | `LLM_MODEL` | Not configured in active runtime | Not tested; no credential available |

The safe runtime configuration check returned provider `fallback`, configured model `gpt-4o-mini`, no credential, no endpoint, and `live_provider_ready=false`. No API key value was read or displayed. The repository contains no provider/model registry endpoint and no dynamic model-list integration. No Groq or OpenRouter adapter was found; this repair preserves the providers already present and does not claim unimplemented providers.

## After this repair

Ordinary text generation uses the existing provider setting and model through `LLMService.generate_response()`. OpenAI-compatible, Ollama, Anthropic, and Gemini request formats are handled separately. Chat API tests use mocked transport responses; no provider was labeled connected or claimed tested live. A real response still requires a valid provider configuration in `backend/.env` or the process environment.
