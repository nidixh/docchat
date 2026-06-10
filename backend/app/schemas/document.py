"""Request/response schemas for document endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentRead(BaseModel):
    """Metadata for an uploaded document (file bytes are never returned)."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Unique document id.")
    filename: str = Field(
        description="Original filename as uploaded.", examples=["paper.pdf"]
    )
    content_type: str = Field(
        description="Canonical MIME type derived from the file extension.",
        examples=["application/pdf"],
    )
    size_bytes: int = Field(description="Raw file size in bytes.", examples=[48213])
    chunk_count: int = Field(
        description="Number of text chunks indexed for retrieval "
        "(0 until the document has been processed)."
    )
    embedding_model: str = Field(
        description="Provider/model that embedded this document's chunks; "
        "queries require the same provider to be active.",
        examples=["ollama/nomic-embed-text"],
    )
    created_at: datetime = Field(description="Upload timestamp (UTC).")
