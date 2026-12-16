"""Extract plain text from uploaded CV files (.pdf, .txt, .md)."""

from __future__ import annotations

import io
from pathlib import Path
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


def extract_text_from_upload(filename: str, content: bytes) -> str:
    """Extract readable text from an uploaded resume file."""
    ext = Path(filename or "").suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext or 'unknown'}'. Please upload a .pdf, .txt, or .md file."
        )
    if not content:
        raise ValueError("Uploaded file is empty.")

    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(content))
        pages: list[str] = []
        for page in reader.pages:
            text = page.extract_text() or ""
            if text.strip():
                pages.append(text.strip())
        extracted = "\n\n".join(pages).strip()
    else:
        try:
            extracted = content.decode("utf-8").strip()
        except UnicodeDecodeError:
            extracted = content.decode("latin-1", errors="ignore").strip()

    if len(extracted) < 30:
        raise ValueError(
            "Could not extract enough text from the uploaded CV. "
            "If this is a scanned image PDF, export it as selectable text or paste/edit your profile."
        )
    return extracted
