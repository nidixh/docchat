"""The AI query endpoint — RAG retrieval + streamed generation over SSE."""

import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession, Llm
from app.api.routes.documents import get_owned_document
from app.core.errors import AppError, ConflictError
from app.models import Document
from app.schemas.query import QueryRequest, SourceChunk
from app.services import rag
from app.services.llm.base import LLMProvider

router = APIRouter(tags=["query"])
logger = logging.getLogger("docchat.query")


def sse(event: str, data: object) -> str:
    """Format one server-sent event."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def answer_stream(
    document: Document,
    question: str,
    ranked: list[tuple],
    provider: LLMProvider,
) -> AsyncIterator[str]:
    """Yield SSE events: sources, then token deltas, then done.

    Failures after streaming has begun can no longer change the HTTP status,
    so they are reported in-band as an `error` event the client listens for.
    """
    sources = [
        SourceChunk(chunk_index=chunk.idx, text=chunk.text, score=round(score, 4))
        for chunk, score in ranked
    ]
    yield sse("sources", [source.model_dump() for source in sources])

    system, user = rag.build_prompt(document, ranked, question)
    try:
        async for delta in provider.generate_stream(system, user):
            yield sse("token", {"text": delta})
    except AppError as exc:
        yield sse("error", {"detail": exc.detail, "code": exc.code})
        return
    except Exception:
        logger.exception("generation failed mid-stream")
        yield sse("error", {"detail": "Generation failed", "code": "GENERATION_FAILED"})
        return
    yield sse("done", {})


@router.post(
    "/query",
    summary="Ask a question about a document",
    description=(
        "Retrieves the most relevant chunks of the chosen document and streams "
        "a grounded answer as **server-sent events**: one `sources` event "
        "(the retrieved excerpts with similarity scores), then `token` events "
        "with text deltas, then `done`. Mid-stream failures arrive as an "
        "`error` event."
    ),
    responses={
        200: {
            "description": "SSE stream (sources → token* → done)",
            "content": {"text/event-stream": {}},
        },
        404: {"description": "Document not found"},
        409: {"description": "Document was embedded with a different provider"},
        503: {"description": "LLM provider unavailable"},
    },
)
async def query_document(
    payload: QueryRequest, current_user: CurrentUser, db: DbSession, llm: Llm
) -> StreamingResponse:
    """Validate, retrieve, then hand off to the SSE generator."""
    document = get_owned_document(db, current_user.id, payload.document_id)

    if document.embedding_model != llm.embed_model_id:
        raise ConflictError(
            f"This document was indexed with '{document.embedding_model}' but "
            f"the active provider embeds with '{llm.embed_model_id}'. "
            "Re-upload the document to query it with the current provider.",
            code="EMBEDDING_MODEL_MISMATCH",
        )

    # Retrieval happens BEFORE the stream opens so provider failures here
    # still produce a proper HTTP error (503), not a broken stream.
    ranked = await rag.retrieve(document, payload.question, llm)

    return StreamingResponse(
        answer_stream(document, payload.question, ranked, llm),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disable proxy buffering (nginx/Render)
        },
    )
