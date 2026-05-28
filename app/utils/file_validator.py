"""
file_validator.py
Validates uploaded files before processing.
Checks: extension, magic bytes, and file size.
"""
import logging
from fastapi import UploadFile, HTTPException

from app.config import ALLOWED_EXTENSIONS, MAX_FILE_SIZE_BYTES, MAX_FILE_SIZE_MB

logger = logging.getLogger(__name__)

# Magic bytes for supported formats
_MAGIC = {
    ".pdf": b"%PDF",
    ".docx": b"PK",   # DOCX is a ZIP archive
}


async def validate_upload(file: UploadFile) -> None:
    """
    Validate a single uploaded file.

    Checks performed:
    1. File extension is in ALLOWED_EXTENSIONS
    2. File is not empty
    3. File size is within MAX_FILE_SIZE_BYTES
    4. File magic bytes match declared extension

    After validation the file stream is seeked back to position 0
    so it can be read again by the extraction service.

    Raises HTTPException(400) on any failure.
    """
    filename = file.filename or "unknown"

    # 1. Check extension
    if "." not in filename:
        raise HTTPException(
            status_code=400,
            detail=f"File '{filename}' has no extension. Only PDF and DOCX are supported.",
        )

    ext = "." + filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        allowed_str = ", ".join(sorted(list(ALLOWED_EXTENSIONS)))
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{ext}' for '{filename}'. "
                f"Only {allowed_str} files are accepted."
            ),
        )

    # 2 & 3. Read content for size + magic check
    content = await file.read()

    if len(content) == 0:
        raise HTTPException(
            status_code=400,
            detail=f"File '{filename}' is empty. Please upload a valid document.",
        )

    if len(content) > MAX_FILE_SIZE_BYTES:
        size_mb = len(content) / (1024 * 1024)
        raise HTTPException(
            status_code=400,
            detail=(
                f"File '{filename}' is {size_mb:.1f} MB, which exceeds the "
                f"{MAX_FILE_SIZE_MB} MB limit."
            ),
        )

    # 4. Magic bytes check
    expected_magic = _MAGIC.get(ext, b"")
    if expected_magic and not content.startswith(expected_magic):
        raise HTTPException(
            status_code=400,
            detail=(
                f"File '{filename}' does not appear to be a valid {ext.upper()} file. "
                "Please ensure the file is not corrupted."
            ),
        )

    # Seek back so extractor can read the file fresh
    await file.seek(0)
    logger.debug(f"File validated: '{filename}' ({len(content)} bytes)")
