"""RAG core: chunking, embedding, retrieval, and prompt assembly.

Retrieval is a brute-force cosine scan in numpy over one document's chunk
vectors. At this scale (a few hundred chunks) that is sub-millisecond, so a
vector database would add an infrastructure dependency with no measurable
benefit — the honest trade-off is documented in the README.
"""

import numpy as np
from sqlalchemy.orm import Session

from app.models import Chunk, Document
from app.services.llm.base import LLMProvider

CHUNK_SIZE = 800  # characters per chunk (~150-200 tokens)
CHUNK_OVERLAP = 150  # window overlap when splitting oversized paragraphs
TOP_K = 4  # chunks handed to the model as context


def chunk_text(
    text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP
) -> list[str]:
    """Split text into retrieval chunks, preferring paragraph boundaries.

    Whole paragraphs are packed greedily up to ``chunk_size``; a paragraph
    longer than ``chunk_size`` is split with a sliding window of ``overlap``
    characters so no sentence is lost at a hard cut.
    """
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current:
            chunks.append(current)
            current = ""

    for paragraph in paragraphs:
        if len(paragraph) > chunk_size:
            flush()
            step = chunk_size - overlap
            for start in range(0, len(paragraph), step):
                window = paragraph[start : start + chunk_size]
                chunks.append(window)
                if start + chunk_size >= len(paragraph):
                    break
        elif len(current) + len(paragraph) + 2 <= chunk_size:
            current = f"{current}\n\n{paragraph}" if current else paragraph
        else:
            flush()
            current = paragraph
    flush()
    return chunks


def _to_blob(vector: list[float]) -> bytes:
    """Serialize an embedding as little-endian float32 bytes for storage."""
    return np.asarray(vector, dtype=np.float32).tobytes()


def _from_blob(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


async def index_document(
    db: Session, document: Document, text: str, provider: LLMProvider
) -> None:
    """Chunk and embed a document's text, attaching Chunk rows (uncommitted).

    Raises:
        ProviderUnavailableError: if embedding fails — the caller's
            transaction is never committed, so a failed upload leaves no
            partial state behind.
    """
    pieces = chunk_text(text)
    vectors = await provider.embed(pieces)
    document.embedding_model = provider.embed_model_id
    document.chunks = [
        Chunk(idx=i, text=piece, embedding=_to_blob(vector))
        for i, (piece, vector) in enumerate(zip(pieces, vectors))
    ]
    db.add(document)


async def retrieve(
    document: Document, question: str, provider: LLMProvider, top_k: int = TOP_K
) -> list[tuple[Chunk, float]]:
    """Return the document chunks most similar to the question, best first.

    Cosine similarity between the question embedding and every chunk
    embedding, computed as a single normalized matrix-vector product.
    """
    chunks = document.chunks
    if not chunks:
        return []
    (query_vector,) = await provider.embed([question])
    query = np.asarray(query_vector, dtype=np.float32)
    matrix = np.stack([_from_blob(chunk.embedding) for chunk in chunks])

    matrix_norms = np.linalg.norm(matrix, axis=1)
    query_norm = np.linalg.norm(query)
    denominator = np.maximum(matrix_norms * query_norm, 1e-12)
    scores = (matrix @ query) / denominator

    order = np.argsort(scores)[::-1][:top_k]
    return [(chunks[i], float(scores[i])) for i in order]


def build_prompt(
    document: Document, ranked: list[tuple[Chunk, float]], question: str
) -> tuple[str, str]:
    """Assemble (system, user) prompts grounding the model in retrieved text."""
    excerpts = "\n\n".join(
        f"[Excerpt {n}]\n{chunk.text}" for n, (chunk, _) in enumerate(ranked, start=1)
    )
    system = (
        "You answer questions about a single document the user uploaded. "
        f"The document is named '{document.filename}'. Use ONLY the excerpts "
        "below as your source. If the excerpts do not contain the answer, say "
        "so plainly instead of guessing. Be concise.\n\n"
        f"{excerpts}"
    )
    return system, question
