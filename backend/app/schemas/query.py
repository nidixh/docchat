"""Request/response schemas for the AI query endpoint."""

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """Ask a question about one of your documents."""

    document_id: int = Field(
        description="Id of an owned document to query.", examples=[1]
    )
    question: str = Field(
        min_length=1,
        max_length=2000,
        description="The question to answer using the document's content.",
        examples=["What are the main conclusions?"],
    )


class SourceChunk(BaseModel):
    """A retrieved excerpt that grounded the answer (sent in the `sources` SSE event)."""

    chunk_index: int = Field(description="Position of the chunk within the document.")
    text: str = Field(description="The excerpt's text.")
    score: float = Field(description="Cosine similarity to the question (higher = closer).")
