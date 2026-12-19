from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.llm_service import LLMRequestError, llm_service

router = APIRouter(prefix="/api/v1/ai", tags=["AI Gateway"])

PROVIDERS: dict[str, dict[str, str]] = {
    "openai": {"label": "OpenAI", "credential": "OPENAI_API_KEY"},
    "anthropic": {"label": "Anthropic Claude", "credential": "ANTHROPIC_API_KEY"},
    "gemini": {"label": "Google Gemini", "credential": "GEMINI_API_KEY"},
    "gemini_enterprise": {"label": "Google Gemini (Cloud ADC)", "credential": "Google Cloud ADC"},
    "groq": {"label": "Groq", "credential": "GROQ_API_KEY"},
    "openrouter": {"label": "OpenRouter", "credential": "OPENROUTER_API_KEY"},
    "ollama": {"label": "Ollama", "credential": "Local endpoint"},
    "openai_compatible": {"label": "OpenAI compatible", "credential": "Configured endpoint"},
}


class ProviderTestRequest(BaseModel):
    provider: Literal["openai", "anthropic", "gemini", "gemini_enterprise", "groq", "openrouter", "ollama", "openai_compatible"]
    model: str | None = Field(default=None, min_length=1, max_length=160)


@router.get("/providers")
def list_provider_status():
    """Return configuration state only; never imply a live connection without a test."""
    return {
        "providers": [
            {
                "provider": provider,
                "label": data["label"],
                "configured": llm_service.is_llm_configured(provider),
                "status": "configured" if llm_service.is_llm_configured(provider) else "not_configured",
                "credential_source": data["credential"],
            }
            for provider, data in PROVIDERS.items()
        ],
        "selected_provider": llm_service.resolve_provider()[0],
        "selected_model": llm_service.settings.llm_model,
        "fallback_provider": llm_service.settings.llm_fallback_provider.strip() or None,
        "fallback_model": llm_service.settings.llm_fallback_model.strip() or None,
    }


@router.post("/providers/test")
def test_provider(payload: ProviderTestRequest):
    """Make a real, minimal provider request and report success only after validation."""
    if not llm_service.is_llm_configured(payload.provider):
        raise HTTPException(status_code=422, detail={"category": "NOT_CONFIGURED", "message": "Configure the provider credential or endpoint before testing."})
    try:
        result = llm_service.generate_response(
            system_prompt="You are checking provider connectivity. Return only the word READY.",
            messages=[{"role": "user", "content": "Reply READY."}],
            model=payload.model,
            provider_override=payload.provider,
        )
    except LLMRequestError as exc:
        raise HTTPException(
            status_code=503 if exc.retryable else 422,
            detail={
                "category": exc.category,
                "message": str(exc),
                "retryable": exc.retryable,
                "retry_after_seconds": exc.retry_after_seconds,
            },
        ) from exc
    return {
        "provider": result.provider,
        "model": result.model,
        "status": "connected",
        "validated": bool(result.content.strip()),
        "latency_ms": result.latency_ms,
        "request_id": result.request_id,
    }
