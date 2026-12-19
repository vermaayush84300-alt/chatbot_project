import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMUnavailableError(RuntimeError):
    """Raised when no live LLM provider is configured or reachable."""


class LLMRequestError(LLMUnavailableError):
    def __init__(self, message: str, category: str, retryable: bool, retry_after_seconds: int | None = None) -> None:
        super().__init__(message)
        self.category = category
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


@dataclass
class LLMChatResponse:
    content: str
    provider: str
    model: str
    request_id: str
    latency_ms: int
    usage: dict[str, Any]


class LLMService:
    """Configurable structured-JSON LLM provider with explicit fallback support."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def resolve_provider(self, provider_override: str | None = None) -> tuple[str, str, str]:
        """Return (provider, api_key, base_url) after inspecting config and env vars."""
        provider = (provider_override or self.settings.llm_provider or "auto").strip().lower()
        configured_provider = (self.settings.llm_provider or "auto").strip().lower()
        # A test/override for another provider must not inherit the configured
        # provider's endpoint (for example, Ollama's localhost URL).
        base_url = self.settings.llm_base_url.strip() if provider == configured_provider else ""

        def key_for(name: str, env_name: str) -> str:
            env_key = os.getenv(env_name, "").strip()
            if env_key:
                return env_key
            settings_key = getattr(self.settings, f"{name}_api_key", "").strip()
            if settings_key:
                return settings_key
            if configured_provider == name or (name == "openai" and configured_provider == "auto"):
                return self.settings.llm_api_key.strip()
            return ""

        if provider == "groq":
            return "groq", key_for("groq", "GROQ_API_KEY"), base_url or "https://api.groq.com/openai/v1"
        if provider == "openrouter":
            return "openrouter", key_for("openrouter", "OPENROUTER_API_KEY"), base_url or "https://openrouter.ai/api/v1"
        if provider == "openai":
            return "openai", key_for("openai", "OPENAI_API_KEY"), base_url or "https://api.openai.com/v1"
        if provider == "anthropic":
            return "anthropic", key_for("anthropic", "ANTHROPIC_API_KEY"), base_url
        if provider == "gemini":
            return "gemini", key_for("gemini", "GEMINI_API_KEY"), base_url
        if provider == "gemini_enterprise":
            return "gemini_enterprise", "", ""
        if provider == "ollama":
            return "ollama", "", base_url or "http://localhost:11434"
        if provider == "openai_compatible":
            return "openai_compatible", self.settings.llm_api_key.strip(), base_url

        if provider == "fallback":
            return "fallback", "", ""
        if provider == "auto":
            openai_key = key_for("openai", "OPENAI_API_KEY")
            anthropic_key = key_for("anthropic", "ANTHROPIC_API_KEY")
            gemini_key = key_for("gemini", "GEMINI_API_KEY")
            if openai_key:
                return "openai", openai_key, base_url or "https://api.openai.com/v1"
            if anthropic_key:
                return "anthropic", anthropic_key, base_url
            if gemini_key:
                return "gemini", gemini_key, base_url
            groq_key = key_for("groq", "GROQ_API_KEY")
            if groq_key:
                return "groq", groq_key, "https://api.groq.com/openai/v1"
            openrouter_key = key_for("openrouter", "OPENROUTER_API_KEY")
            if openrouter_key:
                return "openrouter", openrouter_key, "https://openrouter.ai/api/v1"
            if base_url:
                return "openai_compatible", self.settings.llm_api_key.strip(), base_url
            if self.settings.llm_api_key:
                return "openai", self.settings.llm_api_key.strip(), "https://api.openai.com/v1"
            return "fallback", "", ""

        return provider, "", base_url

    def is_llm_configured(self, provider_override: str | None = None) -> bool:
        provider, api_key, base_url = self.resolve_provider(provider_override)
        if provider == "fallback":
            return False
        if provider == "gemini_enterprise":
            return bool(self.settings.google_cloud_project.strip() and self.settings.google_cloud_location.strip())
        if provider in {"ollama", "openai_compatible"}:
            return bool(base_url)
        return bool(api_key)

    def generate_structured_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_model: type[BaseModel],
    ) -> dict[str, Any]:
        provider, api_key, base_url = self.resolve_provider()
        if provider == "fallback":
            raise LLMUnavailableError("LLM provider is configured in deterministic fallback mode.")

        if provider == "openrouter":
            if not api_key:
                raise LLMUnavailableError("OpenRouter API key is not configured.")
            schema = json.dumps(schema_model.model_json_schema(), ensure_ascii=False)
            raw_text, _ = self._call_openrouter(
                base_url, api_key, self.settings.llm_model,
                f"{system_prompt}\nReturn only JSON matching this schema:\n{schema}",
                [{"role": "user", "content": user_prompt}],
            )
        elif provider in {"openai", "openai_compatible", "groq"}:
            if provider == "openai" and not api_key:
                raise LLMUnavailableError("OpenAI API key is not configured.")
            raw_text = self._call_openai_compatible(
                base_url=base_url,
                api_key=api_key,
                model=self.settings.llm_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
        elif provider == "ollama":
            raw_text = self._call_ollama(
                base_url=base_url,
                model=self.settings.llm_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
        elif provider == "anthropic":
            if not api_key:
                raise LLMUnavailableError("Anthropic API key is not configured.")
            raw_text = self._call_anthropic(
                api_key=api_key,
                model=self.settings.llm_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
        elif provider == "gemini":
            if not api_key:
                raise LLMUnavailableError("Gemini API key is not configured.")
            raw_text = self._call_gemini(
                api_key=api_key,
                model=self.settings.llm_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
        elif provider == "gemini_enterprise":
            raw_text = self._call_gemini_enterprise(
                model=self.settings.llm_model,
                system_prompt=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
        else:
            raise LLMUnavailableError(f"Unsupported LLM provider '{provider}'.")

        parsed = self._extract_json_object(raw_text)
        try:
            validated = schema_model.model_validate(parsed)
        except ValidationError as exc:
            raise LLMUnavailableError("The AI response did not match the requested schema.") from exc
        return validated.model_dump()

    def generate_response(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        model: str | None = None,
        provider_override: str | None = None,
    ) -> LLMChatResponse:
        """Generate ordinary assistant text through the configured official provider API."""
        # Provider checks and explicit provider tests must exercise exactly the
        # selected provider. Chat requests can fail over only when an operator
        # has explicitly configured a backup provider in backend/.env.
        if provider_override is not None:
            return self._generate_response_once(system_prompt, messages, model, provider_override)

        try:
            return self._generate_response_once(system_prompt, messages, model, None)
        except LLMRequestError as primary_error:
            fallback_provider = self.settings.llm_fallback_provider.strip().lower()
            should_fail_over = primary_error.retryable or primary_error.category in {
                "PROVIDER_QUOTA_EXCEEDED",
                "INVALID_API_KEY",
            }
            if not fallback_provider or not should_fail_over:
                raise
            if fallback_provider == self.resolve_provider()[0] or not self.is_llm_configured(fallback_provider):
                raise

            fallback_model = self.settings.llm_fallback_model.strip()
            if not fallback_model:
                raise LLMRequestError(
                    f"The primary AI provider failed ({primary_error}). Set LLM_FALLBACK_MODEL for the configured backup provider.",
                    "BACKUP_MODEL_NOT_CONFIGURED",
                    False,
                ) from primary_error
            try:
                return self._generate_response_once(system_prompt, messages, fallback_model, fallback_provider)
            except LLMRequestError as fallback_error:
                raise LLMRequestError(
                    f"The primary AI provider failed ({primary_error}). The configured backup provider also failed ({fallback_error}).",
                    "ALL_CONFIGURED_PROVIDERS_FAILED",
                    fallback_error.retryable,
                    fallback_error.retry_after_seconds,
                ) from fallback_error

    def _generate_response_once(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        model: str | None,
        provider_override: str | None,
    ) -> LLMChatResponse:
        provider, api_key, base_url = self.resolve_provider(provider_override)
        request_id = f"llmreq_{uuid.uuid4().hex[:12]}"
        chosen_model = (model or self.settings.llm_model).strip()
        if provider == "fallback":
            raise LLMRequestError("No live AI provider is configured.", "MISSING_API_KEY", False)
        if provider == "openrouter" and not api_key:
            raise LLMRequestError(
                "OpenRouter needs an API key. Set OPENROUTER_API_KEY in backend/.env and restart the backend.",
                "MISSING_API_KEY",
                False,
            )
        if provider in {"openai", "anthropic", "gemini", "groq", "openrouter"} and not api_key:
            raise LLMRequestError("The selected AI provider is not configured.", "MISSING_API_KEY", False)
        if provider == "gemini_enterprise" and not self.is_llm_configured(provider):
            raise LLMRequestError(
                "Gemini platform mode needs GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION in backend/.env.",
                "MISSING_GOOGLE_CLOUD_PROJECT",
                False,
            )
        if provider == "openai_compatible" and not base_url:
            raise LLMRequestError("The OpenAI-compatible provider endpoint is not configured.", "MISSING_ENDPOINT", False)
        if provider not in {"openai", "openai_compatible", "ollama", "anthropic", "gemini", "gemini_enterprise", "groq", "openrouter"}:
            raise LLMRequestError("The configured AI provider is not supported.", "UNSUPPORTED_PROVIDER", False)

        started = time.perf_counter()
        try:
            if provider == "openrouter":
                content, usage = self._call_openrouter(base_url, api_key, chosen_model, system_prompt, messages)
            elif provider in {"openai", "openai_compatible", "groq"}:
                url = f"{base_url.rstrip('/')}/chat/completions"
                headers = {"Content-Type": "application/json"}
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                payload = {
                    "model": chosen_model,
                    "temperature": 0.6,
                    "messages": [{"role": "system", "content": system_prompt}, *messages],
                }
                response = httpx.post(url, headers=headers, json=payload, timeout=self.settings.llm_timeout_seconds)
                data = self._checked_json(response)
                choices = data.get("choices")
                if not isinstance(choices, list) or not choices:
                    raise LLMRequestError("The AI provider returned no chat choices. Check the selected model and try again.", "EMPTY_CHOICES", False)
                content = choices[0].get("message", {}).get("content")
                usage = data.get("usage") or {}
            elif provider == "ollama":
                url = f"{base_url.rstrip('/')}/api/chat"
                payload = {
                    "model": chosen_model,
                    "stream": False,
                    "messages": [{"role": "system", "content": system_prompt}, *messages],
                }
                response = httpx.post(url, json=payload, timeout=self.settings.llm_timeout_seconds)
                data = self._checked_json(response)
                content = data["message"]["content"]
                usage = {key: data[key] for key in ("prompt_eval_count", "eval_count") if key in data}
            elif provider == "anthropic":
                response = httpx.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                    json={"model": chosen_model, "max_tokens": 2048, "temperature": 0.6, "system": system_prompt, "messages": messages},
                    timeout=self.settings.llm_timeout_seconds,
                )
                data = self._checked_json(response)
                content = "".join(part.get("text", "") for part in data.get("content", []) if part.get("type") == "text")
                usage = data.get("usage") or {}
            elif provider == "gemini":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{chosen_model}:generateContent"
                response = httpx.post(
                    url,
                    params={"key": api_key},
                    json={
                        "system_instruction": {"parts": [{"text": system_prompt}]},
                        "contents": [
                            {"role": "model" if item["role"] == "assistant" else "user", "parts": [{"text": item["content"]}]}
                            for item in messages
                        ],
                        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 2048},
                    },
                    timeout=self.settings.llm_timeout_seconds,
                )
                data = self._checked_json(response)
                candidates = data.get("candidates")
                if not isinstance(candidates, list) or not candidates:
                    feedback = data.get("promptFeedback") or {}
                    block_reason = feedback.get("blockReason") if isinstance(feedback, dict) else None
                    if block_reason:
                        raise LLMRequestError(
                            f"Gemini blocked this prompt ({block_reason}). Rephrase the request and try again.",
                            "CONTENT_BLOCKED",
                            False,
                        )
                    raise LLMRequestError("Gemini returned no answer candidates. Check model availability and request limits.", "EMPTY_CHOICES", False)
                candidate_content = candidates[0].get("content", {})
                parts = candidate_content.get("parts", []) if isinstance(candidate_content, dict) else []
                content = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
                usage = data.get("usageMetadata") or {}
            else:
                content = self._call_gemini_enterprise(
                    model=chosen_model,
                    system_prompt=system_prompt,
                    messages=messages,
                )
                usage = {}
        except LLMRequestError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMRequestError("The AI provider request timed out.", "REQUEST_TIMEOUT", True) from exc
        except httpx.RequestError as exc:
            raise LLMRequestError("The AI provider could not be reached.", "NETWORK_ERROR", True) from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMRequestError("The AI provider returned an invalid response.", "RESPONSE_VALIDATION_FAILED", False) from exc
        except Exception as exc:
            raise LLMRequestError("The AI provider request failed.", "PROVIDER_UNAVAILABLE", True) from exc

        if not isinstance(content, str) or not content.strip():
            raise LLMRequestError("The AI provider returned an empty response.", "RESPONSE_VALIDATION_FAILED", False)
        return LLMChatResponse(
            content=content.strip(),
            provider=provider,
            model=chosen_model,
            request_id=request_id,
            latency_ms=int((time.perf_counter() - started) * 1000),
            usage=usage if isinstance(usage, dict) else {},
        )

    @staticmethod
    def _checked_json(response: httpx.Response) -> dict[str, Any]:
        if response.status_code >= 400:
            if response.status_code in {401, 403}:
                raise LLMRequestError("AI provider authentication failed. Verify provider credentials.", "INVALID_API_KEY", False)
            if response.status_code == 404:
                raise LLMRequestError("The configured model or provider endpoint was not found.", "MODEL_NOT_FOUND", False)
            if response.status_code == 402:
                raise LLMRequestError("The AI provider requires available credits for this request.", "PROVIDER_QUOTA_EXCEEDED", False)
            if response.status_code == 429:
                try:
                    body = response.json()
                except ValueError:
                    body = {}
                provider_error = body.get("error", {}) if isinstance(body, dict) else {}
                if not isinstance(provider_error, dict):
                    provider_error = {}
                error_code = str(provider_error.get("code") or provider_error.get("type") or "").lower()
                error_text = str(provider_error.get("message") or "").lower()
                quota_markers = ("quota", "billing", "insufficient_quota", "usage_limit", "hard_limit")
                if any(marker in error_code or marker in error_text for marker in quota_markers):
                    raise LLMRequestError(
                        "The AI provider account has reached its usage quota. Add available provider quota or configure another provider, then retry.",
                        "PROVIDER_QUOTA_EXCEEDED",
                        False,
                    )
                retry_after = response.headers.get("Retry-After", "").strip()
                try:
                    retry_after_seconds = max(1, min(3600, int(float(retry_after)))) if retry_after else None
                except ValueError:
                    retry_after_seconds = None
                wait_message = f" Wait about {retry_after_seconds} seconds before retrying." if retry_after_seconds else " Try again shortly."
                raise LLMRequestError(
                    f"The AI provider is temporarily rate-limiting requests.{wait_message}",
                    "RATE_LIMIT_EXCEEDED",
                    True,
                    retry_after_seconds,
                )
            if response.status_code in {400, 422}:
                raise LLMRequestError("The AI provider rejected the request. Check the model and request configuration.", "INVALID_REQUEST", False)
            raise LLMRequestError("The AI provider is temporarily unavailable.", "PROVIDER_UNAVAILABLE", True)
        data = response.json()
        if not isinstance(data, dict):
            raise LLMRequestError("The AI provider returned an invalid response.", "RESPONSE_VALIDATION_FAILED", False)
        return data

    def _call_openrouter(
        self,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> tuple[str, dict[str, Any]]:
        """Call OpenRouter's Responses API with the full conversation context."""
        try:
            response = httpx.post(
                f"{base_url.rstrip('/')}/responses",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "X-OpenRouter-Title": "OpenCrewBot 2.0"},
                json={"model": model, "instructions": system_prompt, "input": messages, "stream": False},
                timeout=self.settings.llm_timeout_seconds,
            )
            data = self._checked_json(response)
            if data.get("status") != "completed":
                raise LLMRequestError("OpenRouter did not complete the response. Check the selected model and try again.", "INCOMPLETE_RESPONSE", True)
            output = data.get("output") or []
            content = "".join(
                part.get("text", "")
                for item in output if isinstance(item, dict) and item.get("type") == "message"
                for part in (item.get("content") or [])
                if isinstance(part, dict) and part.get("type") == "output_text" and isinstance(part.get("text"), str)
            )
            if not content.strip():
                raise LLMRequestError("OpenRouter returned no text. Try another model.", "EMPTY_CHOICES", False)
            usage = data.get("usage")
            return content, usage if isinstance(usage, dict) else {}
        except LLMRequestError:
            raise
        except httpx.TimeoutException as exc:
            raise LLMRequestError("The AI provider request timed out.", "REQUEST_TIMEOUT", True) from exc
        except httpx.RequestError as exc:
            raise LLMRequestError("OpenRouter could not be reached.", "NETWORK_ERROR", True) from exc
        except (ValueError, TypeError) as exc:
            raise LLMRequestError("OpenRouter returned an invalid response.", "RESPONSE_VALIDATION_FAILED", False) from exc

    def _call_openai_compatible(
        self,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload = {
            "model": model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except Exception as exc:
            raise LLMUnavailableError(f"OpenAI-compatible request failed: {exc}") from exc

    def _call_ollama(self, base_url: str, model: str, system_prompt: str, user_prompt: str) -> str:
        url = f"{base_url.rstrip('/')}/api/chat"
        payload = {
            "model": model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data["message"]["content"]
        except Exception as exc:
            raise LLMUnavailableError(f"Ollama request failed: {exc}") from exc

    def _call_anthropic(self, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 2048,
            "temperature": 0.1,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        try:
            with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data["content"][0]["text"]
        except Exception as exc:
            raise LLMUnavailableError(f"Anthropic request failed: {exc}") from exc

    def _call_gemini(self, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        try:
            with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
                resp = client.post(url, headers={"x-goog-api-key": api_key}, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as exc:
            raise LLMUnavailableError(f"Gemini request failed: {exc}") from exc

    def _call_gemini_enterprise(
        self,
        model: str,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> str:
        """Call Gemini platform Interactions API using Google Cloud ADC credentials."""
        try:
            from google import genai
        except ImportError as exc:
            raise LLMRequestError(
                "Gemini platform support is missing from this backend environment. Run pip install -r backend/requirements.txt and restart.",
                "GEMINI_SDK_MISSING",
                False,
            ) from exc

        prompt = "\n\n".join(
            f"{'User' if item.get('role') == 'user' else 'Assistant'}: {item.get('content', '')}"
            for item in messages
        )
        client = None
        try:
            client = genai.Client(
                enterprise=True,
                project=self.settings.google_cloud_project.strip(),
                location=self.settings.google_cloud_location.strip(),
            )
            # Chat history is already stored locally by OpenCrewBot, so opt out
            # of provider-side interaction storage and send only the required turns.
            interaction = client.interactions.create(
                model=model,
                input=prompt,
                system_instruction=system_prompt,
                store=False,
            )
            content = getattr(interaction, "output_text", None)
            if not isinstance(content, str) or not content.strip():
                raise LLMRequestError(
                    "Gemini platform returned an empty answer. Check model access and try again.",
                    "EMPTY_RESPONSE",
                    False,
                )
            return content.strip()
        except LLMRequestError:
            raise
        except Exception as exc:
            description = str(exc).lower()
            status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
            try:
                status_code = int(status_code)
            except (TypeError, ValueError):
                status_code = None
            if "default credentials" in description or "application default credentials" in description:
                raise LLMRequestError(
                    "Google Cloud credentials are missing. Run `gcloud auth application-default login`, then restart the backend.",
                    "MISSING_GOOGLE_CREDENTIALS",
                    False,
                ) from exc
            if status_code in {401, 403}:
                raise LLMRequestError(
                    "Google Cloud denied access. Check that the Gemini platform API is enabled and this account has the Vertex AI User role on the project.",
                    "GOOGLE_CLOUD_PERMISSION_DENIED",
                    False,
                ) from exc
            if status_code == 404:
                raise LLMRequestError("The Gemini model or project location was not found.", "MODEL_NOT_FOUND", False) from exc
            if status_code == 429:
                quota_markers = ("quota", "billing", "resource exhausted", "usage limit")
                if any(marker in description for marker in quota_markers):
                    raise LLMRequestError(
                        "The Gemini project has reached its quota. Check Google Cloud billing and Gemini platform quotas.",
                        "PROVIDER_QUOTA_EXCEEDED",
                        False,
                    ) from exc
                raise LLMRequestError("Gemini is temporarily rate-limiting requests. Wait briefly and retry.", "RATE_LIMIT_EXCEEDED", True) from exc
            if status_code == 400:
                raise LLMRequestError("Gemini rejected the request. Check the model and request configuration.", "INVALID_REQUEST", False) from exc
            raise LLMRequestError("The Gemini platform request failed. Check Google Cloud credentials, API access, and connectivity.", "PROVIDER_UNAVAILABLE", True) from exc
        finally:
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass

    @staticmethod
    def _extract_json_object(raw_text: str) -> dict[str, Any]:
        text = raw_text.strip()
        fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
        if fenced:
            text = fenced.group(1)
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMUnavailableError(f"LLM returned invalid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise LLMUnavailableError("LLM response JSON must be an object.")
        return data


llm_service = LLMService()
