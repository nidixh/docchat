"""Text extraction from uploaded files (.txt, .md, .pdf).

Files are validated by extension, not by the client-supplied Content-Type
header — the header is trivially spoofable, while the extension determines
which parser we actually run (and that parser then fails loudly on
mismatched bytes).
"""

from io import BytesIO
from pathlib import PurePosixPath, PureWindowsPath

from pypdf import PdfReader

from app.core.errors import UnprocessableError, UnsupportedMediaTypeError

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".pdf": "application/pdf",
}


def file_extension(filename: str) -> str:
    """Return the lowercased extension, handling both / and \\ separators."""
    name = PureWindowsPath(PurePosixPath(filename).name).name
    dot = name.rfind(".")
    return name[dot:].lower() if dot != -1 else ""


def validate_extension(filename: str) -> str:
    """Return the canonical content type for the file, or raise 415."""
    ext = file_extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise UnsupportedMediaTypeError(
            f"Unsupported file type '{ext or filename}'. Allowed: {allowed}",
            code="UNSUPPORTED_FILE_TYPE",
        )
    return ALLOWED_EXTENSIONS[ext]


def extract_text(data: bytes, filename: str) -> str:
    """Extract plain text from an uploaded file's bytes.

    Raises:
        UnsupportedMediaTypeError: extension not in the allowlist (415).
        UnprocessableError: parseable type but no usable text, e.g. a
            corrupt PDF or a scanned/image-only PDF (422).
    """
    ext = file_extension(filename)
    validate_extension(filename)

    if ext in (".txt", ".md"):
        text = data.decode("utf-8", errors="replace")
    else:  # .pdf
        try:
            reader = PdfReader(BytesIO(data))
            text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise UnprocessableError(
                "Could not parse PDF file", code="UNREADABLE_FILE"
            ) from exc

    if not text.strip():
        raise UnprocessableError(
            "No extractable text found in file (is it empty or a scanned image?)",
            code="NO_TEXT_CONTENT",
        )
    return text
