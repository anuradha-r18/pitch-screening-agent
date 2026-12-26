"""Document text extraction (PDF, PPTX, DOCX, TXT/MD) + upload storage.

Builds on the original extract_text.py (pypdf + python-pptx), adding DOCX,
tables/notes in PPTX, size/type validation and safe storage.
"""
from __future__ import annotations

import hashlib
import io
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings

ALLOWED = {
    ".pdf": "application/pdf",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}
MAX_CHARS = 120_000


class ExtractionError(ValueError):
    pass


def clean_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


_SENTENCE_END = (".", "!", "?", ":", ";")


def reflow_pdf_text(text: str) -> str:
    """pypdf often emits one word per line (with blank lines between) for justified text.
    Re-join fragments that clearly continue the previous line."""
    lines = [ln.strip() for ln in text.split("\n")]
    out: list[str] = []
    for ln in lines:
        if not ln:
            continue
        if out:
            prev = out[-1]
            continues = (ln[0].islower() or ln[0] in ",.);:%") or (len(prev) < 40 and not prev.endswith(_SENTENCE_END) and not ln[0] in "●•-–*0123456789" and len(ln.split()) <= 3)
            if continues and not prev.startswith("[Page") and not prev.endswith(_SENTENCE_END):
                sep = "" if ln[0] in ",.);:%" else " "
                out[-1] = prev + sep + ln
                continue
        out.append(ln)
    return "\n".join(out)


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # noqa: BLE001
                raise ExtractionError("This PDF is password-protected. Please upload an unlocked copy.") from exc
        pages = [(p.extract_text() or "") for p in reader.pages]
    except ExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("Could not read this PDF. It may be corrupted.") from exc
    return "\n\n".join(f"[Page {i + 1}]\n{reflow_pdf_text(t)}" for i, t in enumerate(pages) if t.strip())


def _pptx(data: bytes) -> str:
    from pptx import Presentation

    try:
        prs = Presentation(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("Could not read this PowerPoint file.") from exc
    slides = []
    for i, slide in enumerate(prs.slides, 1):
        chunks: list[str] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
                chunks.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    chunks.append(" | ".join(c.text for c in row.cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text
            if notes.strip():
                chunks.append(f"(Speaker notes) {notes}")
        body = "\n".join(c for c in chunks if c.strip())
        if body:
            slides.append(f"[Slide {i}]\n{body}")
    return "\n\n".join(slides)


def _docx(data: bytes) -> str:
    import docx

    try:
        d = docx.Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("Could not read this Word document.") from exc
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text for c in row.cells))
    return "\n".join(parts)


def extract_text(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".ppt":
        raise ExtractionError("Legacy .ppt files are not supported. Please save as .pptx or PDF.")
    if ext == ".doc":
        raise ExtractionError("Legacy .doc files are not supported. Please save as .docx or PDF.")
    if ext not in ALLOWED:
        raise ExtractionError(f"Unsupported file type '{ext}'. Upload PDF, PPTX, DOCX or TXT.")
    if ext == ".pdf":
        text = _pdf(data)
    elif ext == ".pptx":
        text = _pptx(data)
    elif ext == ".docx":
        text = _docx(data)
    else:
        text = data.decode("utf-8", errors="ignore")
    text = clean_text(text)[:MAX_CHARS]
    if len(text) < 50:
        raise ExtractionError(
            "We couldn't find readable text in this file. If it is a scanned/image-only deck, "
            "please export a text-based PDF or paste your pitch as text."
        )
    return text


@dataclass
class StoredFile:
    path: str
    sha256: str
    size: int


def validate_upload(filename: str, data: bytes) -> None:
    if not data:
        raise ExtractionError("The uploaded file is empty.")
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ExtractionError(f"File is larger than {settings.MAX_UPLOAD_MB} MB.")
    ext = Path(filename).suffix.lower()
    if ext == ".pdf" and not data.startswith(b"%PDF"):
        raise ExtractionError("This file does not look like a valid PDF.")
    if ext in (".pptx", ".docx") and not data.startswith(b"PK"):
        raise ExtractionError("This file does not look like a valid Office document.")


def store_file(filename: str, data: bytes) -> StoredFile:
    """Local disk storage. Files are never served directly — only via an authorised endpoint.
    For multi-instance deployments point UPLOAD_DIR at shared storage or swap for S3/GCS."""
    digest = hashlib.sha256(data).hexdigest()
    ext = Path(filename).suffix.lower()
    folder = Path(settings.UPLOAD_DIR) / digest[:2]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(data)
    return StoredFile(path=str(path), sha256=digest, size=len(data))
