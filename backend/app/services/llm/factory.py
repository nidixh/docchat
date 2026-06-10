"""Provider selection — the single point where LLM_PROVIDER is interpreted."""

from app.config import get_settings
from app.core.errors import ProviderUnavailableError
from app.services.llm.base import LLMProvider
from app.services.llm.gemini import GeminiProvider
from app.services.llm.ollama import OllamaProvider


def get_provider() -> LLMProvider:
    """Build the active provider from settings.

    Raises:
        ProviderUnavailableError: misconfiguration (unknown provider name or
            Gemini selected without an API key) — surfaces as a 503 with an
            actionable message rather than a deep stack trace.
    """
    settings = get_settings()
    name = settings.llm_provider.lower()

    if name == "ollama":
        return OllamaProvider(
            base_url=settings.ollama_base_url,
            chat_model=settings.ollama_chat_model,
            embed_model=settings.ollama_embed_model,
        )
    if name == "gemini":
        if not settings.gemini_api_key:
            raise ProviderUnavailableError(
                "LLM_PROVIDER is 'gemini' but GEMINI_API_KEY is not set",
                code="PROVIDER_MISCONFIGURED",
            )
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            chat_model=settings.gemini_chat_model,
            embed_model=settings.gemini_embed_model,
        )
    raise ProviderUnavailableError(
        f"Unknown LLM_PROVIDER '{settings.llm_provider}' (expected 'ollama' or 'gemini')",
        code="PROVIDER_MISCONFIGURED",
    )
