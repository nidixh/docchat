"""Provider-abstracted LLM layer.

The rest of the application depends only on :class:`LLMProvider` and
:func:`get_provider`; which concrete backend (local Ollama, cloud Gemini)
answers is purely an environment-variable concern.
"""

from app.services.llm.base import LLMProvider
from app.services.llm.factory import get_provider

__all__ = ["LLMProvider", "get_provider"]
