"""Ollama provider — local, free, the default backend.

Talks to the Ollama REST API (https://github.com/ollama/ollama/blob/main/docs/api.md):
``/api/embed`` for embeddings and ``/api/chat`` with ``stream: true``, which
returns newline-delimited JSON objects.
"""

import json
from collections.abc import AsyncIterator

import httpx

from app.core.errors import ProviderUnavailableError
from app.services.llm.base import LLMProvider

# Generous read timeout: a cold local model can take a while to load.
TIMEOUT = httpx.Timeout(connect=10.0, read=300.0, write=30.0, pool=10.0)


class OllamaProvider(LLMProvider):
    """LLM backend served by a local Ollama instance."""

    def __init__(self, base_url: str, chat_model: str, embed_model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.chat_model = chat_model
        self.embed_model = embed_model

    @property
    def embed_model_id(self) -> str:
        return f"ollama/{self.embed_model}"

    def _error(self, exc: Exception) -> ProviderUnavailableError:
        # An HTTP status means Ollama answered but refused (e.g. 501 when the
        # model lacks the embedding capability) — relay its reason. Anything
        # else is a connectivity problem.
        if isinstance(exc, httpx.HTTPStatusError):
            detail = f"Ollama returned {exc.response.status_code}"
            try:
                detail += f": {exc.response.json()['error']}"
            except Exception:
                pass
            return ProviderUnavailableError(detail, code="PROVIDER_UNAVAILABLE")
        return ProviderUnavailableError(
            f"Ollama is not reachable at {self.base_url} — is `ollama serve` "
            f"running and the model pulled?",
            code="PROVIDER_UNAVAILABLE",
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed texts via POST /api/embed."""
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                response = await client.post(
                    f"{self.base_url}/api/embed",
                    json={"model": self.embed_model, "input": texts},
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise self._error(exc) from exc
        embeddings = response.json().get("embeddings")
        if not embeddings or len(embeddings) != len(texts):
            raise ProviderUnavailableError(
                f"Ollama returned no embeddings for model '{self.embed_model}'",
                code="PROVIDER_BAD_RESPONSE",
            )
        return embeddings

    async def generate_stream(self, system: str, user: str) -> AsyncIterator[str]:
        """Stream chat deltas via POST /api/chat (NDJSON stream)."""
        payload = {
            "model": self.chat_model,
            "stream": True,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=payload
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        message = json.loads(line)
                        delta = message.get("message", {}).get("content", "")
                        if delta:
                            yield delta
                        if message.get("done"):
                            return
        except httpx.HTTPError as exc:
            raise self._error(exc) from exc
