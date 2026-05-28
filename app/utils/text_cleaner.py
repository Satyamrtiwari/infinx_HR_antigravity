"""
text_cleaner.py
Cleans raw extracted text from PDFs and DOCX files.
Removes noise characters, normalizes whitespace, and strips junk lines.
"""
import re


def clean_text(text: str) -> str:
    """
    Normalize and clean raw extracted document text.

    Steps:
    1. Normalize line endings to \\n
    2. Remove non-printable characters (keep newlines and tabs)
    3. Remove lines that are too short to be meaningful
    4. Collapse multiple spaces
    5. Collapse excessive blank lines
    6. Strip leading/trailing whitespace

    Returns cleaned text string.
    """
    if not text:
        return ""

    # 1. Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 2. Remove non-printable characters except newline and tab
    text = re.sub(r"[^\x20-\x7E\n\t]", " ", text)

    # 3. Remove lines shorter than 2 visible characters (noise)
    lines = text.split("\n")
    lines = [line for line in lines if len(line.strip()) > 1]
    text = "\n".join(lines)

    # 4. Collapse multiple spaces into one
    text = re.sub(r" {2,}", " ", text)

    # 5. Collapse 3+ consecutive blank lines into 2
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
