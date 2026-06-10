"""The LLM provider interface.

Both capabilities the app needs — embedding text for retrieval and
streaming a generated answer — are defined here. Concrete providers are
thin HTTP adapters; swapping providers can never require touching
application logic, only the LLM_PROVIDER environment variable.
"""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator


class LLMProvider(ABC):
    """Abstract chat + embedding backend."""

    @property
    @abstractmethod
    def embed_model_id(self) -> str:
        """Stable identifier of the embedding model, e.g. 'ollama/nomic-embed-text'.

        Stored on each document at indexing time: vectors from different
        models live in different spaces and must never be compared.
        """

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts, preserving order.

        Raises:
            ProviderUnavailableError: backend unreachable or rejected the call.
        """

    @abstractmethod
    def generate_stream(self, system: str, user: str) -> AsyncIterator[str]:
        """Stream the model's answer as text deltas.

        Args:
            system: system prompt (instructions + retrieved context).
            user: the user's question.

        Yields:
            Incremental text fragments, in order.

        Raises:
            ProviderUnavailableError: backend unreachable or rejected the call.
        """
