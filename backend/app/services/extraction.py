"""Document text extraction (PDF, PPTX, DOCX, TXT/MD) + upload storage.

Builds on the original extract_text.py (pypdf + python-pptx), adding DOCX,
tables/notes in PPTX, size/type validation and safe storage.

Slides that are really pictures (Canva exports, scans, screenshots) have no text layer. This module
only detects them; services/slide_reader.py reads them with Gemini in the background worker.
"""
from __future__ import annotations

import hashlib
import io
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from app.core.config import settings

ALLOWED = {
    ".pdf": "application/pdf",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}
MAX_CHARS = 120_000
MIN_CHARS = 50
NO_TEXT_MESSAGE = (
    "We couldn't find readable text in this file. Please upload a clearer copy or paste your pitch as text."
)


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


@dataclass
class ParsedDocument:
    """Text layer of a document plus the visual parts that only an AI reader can see.

    `targets` maps a stable key to the section (page / slide / image number) it belongs to.
    Keys are derived from document order, so re-parsing the same file gives the same keys.
    """

    label: str                                    # Page | Slide | Image
    sections: dict[int, str] = field(default_factory=dict)
    targets: dict[int, int] = field(default_factory=dict)
    build: Callable[[list[int]], list[tuple[bytes, str]]] | None = None  # keys -> attachments for the AI reader


LOW_TEXT_CHARS = 100            # fewer characters than this: the page is probably a picture
LARGE_IMAGE_PIXELS = 300_000    # e.g. 640x480: big enough to carry text worth reading
SMALL_IMAGE_PIXELS = 10_000     # icons and bullets
DRAWN_PAGE_BYTES = 1_500        # drawing instructions on a page whose text was converted to outlines


def _pdf_image_pixels(resources, depth: int = 0) -> int:
    """Largest image on a page, from its declared size (nothing is decoded)."""
    largest = 0
    try:
        xobjects = resources.get_object().get("/XObject")
        for ref in (xobjects.get_object() if xobjects is not None else {}).values():
            obj = ref.get_object()
            if obj.get("/Subtype") == "/Image":
                largest = max(largest, int(obj.get("/Width", 0)) * int(obj.get("/Height", 0)))
            elif obj.get("/Subtype") == "/Form" and depth < 4 and obj.get("/Resources") is not None:
                largest = max(largest, _pdf_image_pixels(obj["/Resources"], depth + 1))
    except Exception:  # noqa: BLE001 - malformed resources: fall back to the text layer
        pass
    return largest


def _pdf_needs_reading(page, text: str) -> bool:
    pixels = _pdf_image_pixels(page.get("/Resources") or {}) if page.get("/Resources") is not None else 0
    if len(text.strip()) >= LOW_TEXT_CHARS:
        return pixels >= LARGE_IMAGE_PIXELS
    if pixels >= SMALL_IMAGE_PIXELS:
        return True
    try:
        contents = page.get_contents()
        return contents is not None and len(contents.get_data()) >= DRAWN_PAGE_BYTES
    except Exception:  # noqa: BLE001
        return False


def _parse_pdf(data: bytes) -> ParsedDocument:
    from pypdf import PdfReader, PdfWriter

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # noqa: BLE001
                raise ExtractionError("This PDF is password-protected. Please upload an unlocked copy.") from exc
        texts = [(p.extract_text() or "") for p in reader.pages]
        doc = ParsedDocument("Page", {i: reflow_pdf_text(t) for i, t in enumerate(texts, 1)})
        doc.targets = {i: i for i, (p, t) in enumerate(zip(reader.pages, texts), 1) if _pdf_needs_reading(p, t)}
    except ExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("Could not read this PDF. It may be corrupted.") from exc

    def build(keys: list[int]) -> list[tuple[bytes, str]]:
        writer = PdfWriter()
        for k in keys:
            writer.add_page(reader.pages[k - 1])
        buf = io.BytesIO()
        writer.write(buf)
        return [(buf.getvalue(), "application/pdf")]

    doc.build = build
    return doc


_AI_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}


def _office_images(part) -> list[tuple[str, bytes]]:
    """Every image a slide/document refers to (pictures, picture fills and backgrounds), in document order."""
    from docx.opc.constants import RELATIONSHIP_TYPE as RT

    rels = [r for r in part.rels.values() if r.reltype == RT.IMAGE and not r.is_external]
    xml = part.blob.decode("utf-8", errors="ignore")
    order = {r.rId: xml.find(f'"{r.rId}"') for r in rels}
    return [(r.target_part.content_type, r.target_part.blob) for r in sorted(rels, key=lambda r: order[r.rId])]


def _readable_image(content_type: str, blob: bytes) -> tuple[bytes, str] | None:
    """The image in a format the AI reader accepts, or None when it is an icon or cannot be opened."""
    from PIL import Image

    try:
        with Image.open(io.BytesIO(blob)) as im:
            if im.width * im.height < SMALL_IMAGE_PIXELS * 4:
                return None
            if content_type in _AI_IMAGE_TYPES:
                return blob, content_type
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "PNG")
            return buf.getvalue(), "image/png"
    except Exception:  # noqa: BLE001 - e.g. EMF/WMF vector art
        return None


def _add_images(doc: ParsedDocument, found: list[tuple[int, str, bytes]]) -> None:
    images: dict[int, tuple[bytes, str]] = {}
    seen: set[str] = set()
    for section, content_type, blob in found:
        digest = hashlib.sha256(blob).hexdigest()
        if digest in seen:  # the same logo on every slide is read once
            continue
        seen.add(digest)
        image = _readable_image(content_type, blob)
        if image:
            key = len(images) + 1
            images[key] = image
            doc.targets[key] = section or key
    doc.build = lambda keys: [images[k] for k in keys]


def _shape_text(shapes) -> list[str]:
    chunks: list[str] = []
    for shape in shapes:
        if hasattr(shape, "shapes"):  # grouped shapes
            chunks += _shape_text(shape.shapes)
        if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
            chunks.append(shape.text_frame.text)
        if getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                chunks.append(" | ".join(c.text for c in row.cells))
    return chunks


def _parse_pptx(data: bytes) -> ParsedDocument:
    from pptx import Presentation

    try:
        prs = Presentation(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("Could not read this PowerPoint file.") from exc
    doc = ParsedDocument("Slide")
    found: list[tuple[int, str, bytes]] = []
    for i, slide in enumerate(prs.slides, 1):
        chunks = _shape_text(slide.shapes)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text
            if notes.strip():
                chunks.append(f"(Speaker notes) {notes}")
        doc.sections[i] = "\n".join(c for c in chunks if c.strip())
        found += [(i, ct, blob) for ct, blob in _office_images(slide.part)]
    _add_images(doc, found)
    return doc


def _parse_docx(data: bytes) -> ParsedDocument:
    import docx

    try:
        d = docx.Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError("Could not read this Word document.") from exc
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text for c in row.cells))
    doc = ParsedDocument("Image", {0: "\n".join(parts)})
    _add_images(doc, [(0, ct, blob) for ct, blob in _office_images(d.part)])
    return doc


def _normalise(line: str) -> str:
    return re.sub(r"\W+", "", line).lower()


def _new_lines(text: str, known: str) -> list[str]:
    """Lines of `text` missing from `known`. Short lines must match a whole line, so that a
    figure such as "70%" is not dropped just because "1700" appears elsewhere."""
    lines, blob = {_normalise(ln) for ln in known.split("\n")}, _normalise(known)
    out = []
    for ln in text.split("\n"):
        n = _normalise(ln)
        if n and n not in lines and not (len(n) >= 12 and n in blob):
            out.append(ln.strip())
    return out


def merge_section(layer: str, read: str) -> str:
    """Combine a page's own text with what the AI reader saw, without repeating lines both contain."""
    if len(layer.strip()) < LOW_TEXT_CHARS and len(read.strip()) >= len(layer.strip()):
        return "\n".join([read.strip(), *_new_lines(layer, read)])
    extra = _new_lines(read, layer)
    return layer + ("\n(Text in images)\n" + "\n".join(extra) if extra else "")


def build_text(doc: ParsedDocument, read: dict[int, str] | None = None) -> str:
    """Final document text in reading order. `read` holds AI-read text by target key."""
    by_section: dict[int, list[str]] = {}
    for key, text in sorted((read or {}).items()):
        if key in doc.targets and text.strip():
            by_section.setdefault(doc.targets[key], []).append(text)
    out = []
    for n in sorted(set(doc.sections) | set(by_section)):
        layer = doc.sections.get(n, "")
        body = merge_section(layer, "\n".join(by_section[n])) if n in by_section else layer
        if body.strip():
            out.append(f"[{doc.label} {n}]\n{body}" if n else body)
    return clean_text("\n\n".join(out))[:MAX_CHARS]


def parse_document(filename: str, data: bytes) -> ParsedDocument:
    ext = Path(filename).suffix.lower()
    if ext == ".ppt":
        raise ExtractionError("Legacy .ppt files are not supported. Please save as .pptx or PDF.")
    if ext == ".doc":
        raise ExtractionError("Legacy .doc files are not supported. Please save as .docx or PDF.")
    if ext not in ALLOWED:
        raise ExtractionError(f"Unsupported file type '{ext}'. Upload PDF, PPTX, DOCX or TXT.")
    if ext == ".pdf":
        return _parse_pdf(data)
    if ext == ".pptx":
        return _parse_pptx(data)
    if ext == ".docx":
        return _parse_docx(data)
    return ParsedDocument("Page", {0: data.decode("utf-8", errors="ignore")})


def require_text(text: str) -> str:
    if len(text) < MIN_CHARS:
        raise ExtractionError(NO_TEXT_MESSAGE)
    return text


def extract_text(filename: str, data: bytes) -> str:
    """Text layer only (no AI). Raises when the document has none."""
    return require_text(build_text(parse_document(filename, data)))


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
