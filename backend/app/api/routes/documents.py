"""Document endpoints: upload, list, delete. All owner-scoped."""

from typing import Annotated

from fastapi import APIRouter, File, UploadFile, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, Llm
from app.config import get_settings
from app.core.errors import NotFoundError, PayloadTooLargeError
from app.models import Document
from app.schemas.document import DocumentRead
from app.services import rag, storage
from app.services.extraction import extract_text, validate_extension

router = APIRouter(prefix="/documents", tags=["documents"])


def get_owned_document(db: DbSession, user_id: int, document_id: int) -> Document:
    """Fetch a document by id, scoped to its owner.

    Returns 404 (not 403) when the document exists but belongs to someone
    else, so the API never reveals whether another user's document id exists.
    """
    document = db.scalar(
        select(Document).where(
            Document.id == document_id, Document.owner_id == user_id
        )
    )
    if document is None:
        raise NotFoundError("Document not found", code="DOCUMENT_NOT_FOUND")
    return document


@router.post(
    "",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document",
    description="Upload a .txt, .md, or .pdf file (max 5 MB by default). The "
    "file is stored and its text is chunked and embedded for retrieval. "
    "Returns the document's metadata.",
    responses={
        413: {"description": "File exceeds the size limit"},
        415: {"description": "Unsupported file type"},
        422: {"description": "File contains no extractable text"},
        503: {"description": "Embedding provider unavailable"},
    },
)
async def upload_document(
    file: Annotated[UploadFile, File(description="The document to upload.")],
    current_user: CurrentUser,
    db: DbSession,
    llm: Llm,
) -> Document:
    """Validate, store, and index an uploaded file."""
    settings = get_settings()
    filename = file.filename or "upload"
    content_type = validate_extension(filename)

    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        limit_mb = settings.max_upload_bytes / (1024 * 1024)
        raise PayloadTooLargeError(
            f"File exceeds the {limit_mb:g} MB limit", code="FILE_TOO_LARGE"
        )

    text = extract_text(data, filename)

    # Embed BEFORE persisting anything: if the provider is down (503) the
    # upload fails atomically with no orphaned file or half-indexed row.
    document = Document(
        owner_id=current_user.id,
        filename=filename,
        stored_path="",
        content_type=content_type,
        size_bytes=len(data),
        embedding_model="",
    )
    await rag.index_document(db, document, text, llm)

    document.stored_path = storage.save_upload(data, current_user.id, filename)
    db.commit()
    db.refresh(document)
    return document


@router.get(
    "",
    response_model=list[DocumentRead],
    summary="List my documents",
    description="All documents owned by the authenticated user, newest first.",
)
def list_documents(current_user: CurrentUser, db: DbSession) -> list[Document]:
    """Return the current user's documents, newest first."""
    return list(
        db.scalars(
            select(Document)
            .where(Document.owner_id == current_user.id)
            .order_by(Document.created_at.desc(), Document.id.desc())
        )
    )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document",
    description="Remove a document, its stored file, and all indexed chunks.",
    responses={404: {"description": "Document not found"}},
)
def delete_document(
    document_id: int, current_user: CurrentUser, db: DbSession
) -> None:
    """Delete an owned document (DB row cascades to chunks) and its file."""
    document = get_owned_document(db, current_user.id, document_id)
    storage.delete_file(document.stored_path)
    db.delete(document)
    db.commit()
