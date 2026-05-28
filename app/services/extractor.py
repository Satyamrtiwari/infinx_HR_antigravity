"""
extractor.py
Extracts plain text from uploaded PDF and DOCX files.

Windows-safe: explicitly releases the python-docx Document object
before attempting to delete the temp file (avoids PermissionError
from Windows file locks).
"""
import os
import tempfile
import logging
from fastapi import UploadFile
import fitz                       # PyMuPDF
from docx import Document

from app.utils.text_cleaner import clean_text

logger = logging.getLogger(__name__)


async def extract_text(file: UploadFile) -> str:
    """
    Extract and clean text from a PDF or DOCX UploadFile.

    Raises ValueError if:
      - File is empty
      - File type is not supported
      - Extracted text is empty after cleaning
    """
    content = await file.read()
    filename = file.filename or "unknown"

    if not content:
        raise ValueError(f"File '{filename}' is empty.")

    if filename.lower().endswith(".pdf"):
        return _extract_pdf(content, filename)
    elif filename.lower().endswith(".docx"):
        return _extract_docx(content, filename)
    elif filename.lower().endswith(".txt"):
        return _extract_txt(content, filename)
    else:
        raise ValueError(
            f"Unsupported file type: '{filename}'. Only PDF, DOCX, and TXT are supported."
        )


def _extract_txt(content: bytes, filename: str) -> str:
    """Extract and clean text from plain text files."""
    try:
        raw = content.decode("utf-8")
    except UnicodeDecodeError:
        try:
            raw = content.decode("latin-1")
        except Exception as e:
            raise ValueError(f"Could not decode text file '{filename}': {e}")
    
    cleaned = clean_text(raw)
    if not cleaned:
        raise ValueError(f"Text file '{filename}' contains no extractable text.")
    
    logger.info(f"TXT extracted: '{filename}' — {len(cleaned):,} chars")
    return cleaned


def _extract_pdf(content: bytes, filename: str) -> str:
    """Extract text from a PDF byte stream via a temp file."""
    temp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(content)
            tmp.flush()
            temp_path = tmp.name

        doc = fitz.open(temp_path)
        raw = ""
        for page in doc:
            raw += page.get_text()
        doc.close()
        doc = None  # release handle before file deletion

        cleaned = clean_text(raw)
        if not cleaned:
            raise ValueError(
                f"PDF '{filename}' appears to be image-based or contains no "
                "extractable text. Please upload a text-based PDF."
            )

        logger.info(f"PDF extracted: '{filename}' — {len(cleaned):,} chars")
        return cleaned

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError as e:
                logger.warning(f"Could not delete temp PDF '{temp_path}': {e}")


def _extract_docx(content: bytes, filename: str) -> str:
    """
    Extract text from a DOCX byte stream via a temp file.

    Explicitly sets doc=None before os.unlink to release the Windows
    file lock that python-docx holds on the temp file.
    """
    temp_path: str | None = None
    doc = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
            tmp.write(content)
            tmp.flush()
            temp_path = tmp.name

        doc = Document(temp_path)

        # Extract paragraph text
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]

        # Extract table cell text
        table_texts: list[str] = []
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        table_texts.append(cell.text.strip())

        all_text = "\n".join(paragraphs + table_texts)

        # ── Windows file lock fix ──────────────────────────────────────────
        # Release the Document object BEFORE attempting to delete the temp
        # file. On Windows, python-docx holds a file handle until the object
        # is garbage-collected; setting to None triggers that collection.
        doc = None

        cleaned = clean_text(all_text)
        if not cleaned:
            raise ValueError(
                f"DOCX '{filename}' appears to contain no extractable text."
            )

        logger.info(f"DOCX extracted: '{filename}' — {len(cleaned):,} chars")
        return cleaned

    finally:
        doc = None   # safety — ensure released even on exception
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError as e:
                logger.warning(f"Could not delete temp DOCX '{temp_path}': {e}")