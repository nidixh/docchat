"""On-disk storage for uploaded files.

Files are written under ``UPLOAD_DIR/<user_id>/<uuid><ext>``: the generated
name prevents path traversal and collisions, while the original filename is
kept only as display metadata in the database.
"""

import logging
import uuid
from pathlib import Path

from app.config import get_settings
from app.services.extraction import file_extension

logger = logging.getLogger("docchat.storage")


def save_upload(data: bytes, user_id: int, filename: str) -> str:
    """Persist uploaded bytes and return the stored path (as a string)."""
    upload_root = Path(get_settings().upload_dir)
    user_dir = upload_root / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{file_extension(filename)}"
    path = user_dir / stored_name
    path.write_bytes(data)
    return str(path)


def delete_file(stored_path: str) -> None:
    """Remove a stored file; a missing file is logged, not fatal.

    The DB row is the source of truth — if the file is already gone the
    delete operation should still succeed for the user.
    """
    try:
        Path(stored_path).unlink(missing_ok=True)
    except OSError:
        logger.warning("could not delete stored file %s", stored_path, exc_info=True)
