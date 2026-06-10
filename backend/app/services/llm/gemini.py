"""Gemini provider — the free-tier cloud swap target.

Uses the Generative Language REST API directly with httpx (no SDK): the
surface we need is two endpoints, and a raw adapter keeps this provider
symmetric with the Ollama one. Streaming uses ``streamGenerateContent``
with ``alt=sse`` (server-sent events).
"""

import json
from collections.abc import AsyncIterator

import httpx

from app.core.errors import ProviderUnavailableError
from app.services.llm.base import LLMProvider

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
TIMEOUT = httpx.Timeout(connect=10.0, read=120.0, write=30.0, pool=10.0)


class GeminiProvider(LLMProvider):
    """LLM backend served by Google's Gemini API (free tier)."""

    def __init__(self, api_key: str, chat_model: str, embed_model: str) -> None:
        self.api_key = api_key
        self.chat_model = chat_model
        self.embed_model = embed_model

    @property
    def embed_model_id(self) -> str:
        return f"gemini/{self.embed_model}"

    def _headers(self) -> dict[str, str]:
        # Key goes in a header, not the query string, so it never lands in logs.
        return {"x-goog-api-key": self.api_key}

    def _error(self, exc: Exception) -> ProviderUnavailableError:
        detail = "Gemini API request failed"
        if isinstance(exc, httpx.HTTPStatusError):
            detail = f"Gemini API returned {exc.response.status_code}"
            try:
                detail += f": {exc.response.json()['error']['message']}"
            except Exception:
                pass
        return ProviderUnavailableError(detail, code="PROVIDER_UNAVAILABLE")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed texts via models/{model}:batchEmbedContents."""
        payload = {
            "requests": [
                {
                    "model": f"models/{self.embed_model}",
                    "content": {"parts": [{"text": text}]},
                }
                for text in texts
            ]
        }
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                response = await client.post(
                    f"{BASE_URL}/models/{self.embed_model}:batchEmbedContents",
                    headers=self._headers(),
                    json=payload,
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise self._error(exc) from exc
        embeddings = [item["values"] for item in response.json().get("embeddings", [])]
        if len(embeddings) != len(texts):
            raise ProviderUnavailableError(
                "Gemini returned an unexpected number of embeddings",
                code="PROVIDER_BAD_RESPONSE",
            )
        return embeddings

    async def generate_stream(self, system: str, user: str) -> AsyncIterator[str]:
        """Stream chat deltas via models/{model}:streamGenerateContent (SSE)."""
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
        }
        url = f"{BASE_URL}/models/{self.chat_model}:streamGenerateContent?alt=sse"
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                async with client.stream(
                    "POST", url, headers=self._headers(), json=payload
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[len("data:") :].strip()
                        if not data or data == "[DONE]":
                            continue
                        chunk = json.loads(data)
                        for candidate in chunk.get("candidates", []):
                            for part in candidate.get("content", {}).get("parts", []):
                                if part.get("text"):
                                    yield part["text"]
        except httpx.HTTPError as exc:
            raise self._error(exc) from exc
