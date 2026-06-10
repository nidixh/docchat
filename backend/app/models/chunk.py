"""Document chunk model — the retrieval unit for RAG."""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, LargeBinary, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.document import Document


class Chunk(Base):
    """A contiguous slice of a document's text plus its embedding vector.

    The embedding is stored as raw little-endian float32 bytes (numpy
    ``tobytes()``); at this scale (hundreds of chunks per document) a
    brute-force cosine scan in numpy is sub-millisecond, so a vector
    database would add infrastructure without benefit.
    """

    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    idx: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[bytes] = mapped_column(LargeBinary)

    document: Mapped["Document"] = relationship(back_populates="chunks")
