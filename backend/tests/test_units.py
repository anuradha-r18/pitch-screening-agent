"""Fast unit tests for deterministic logic (no network, no database).

    cd backend && ../venv/bin/python -m pytest tests/test_units.py -q
"""
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.models import EvidenceStatus
from app.services.analysis import heuristic_check
from app.services.extraction import ExtractionError, extract_text, reflow_pdf_text, validate_upload
from app.services.matching import score_investor
from app.services.meetings import build_ics, create_meeting_link
from app.services.scoring import CATEGORIES, WEIGHTS, claim_reliability, weighted_overall
from app.services.similarity import band_for, cosine_to_score


def test_weights_sum_to_100_and_match_spec():
    assert sum(WEIGHTS.values()) == 100
    assert WEIGHTS["problem_solution"] == 15 and WEIGHTS["answer_consistency"] == 5 and WEIGHTS["claim_reliability"] == 5
    assert len(CATEGORIES) == 9


def test_weighted_overall():
    assert weighted_overall({k: 10 for k in WEIGHTS}) == 10.0
    assert weighted_overall({k: 0 for k in WEIGHTS}) == 0.0
    scores = {k: 5 for k in WEIGHTS}
    scores["problem_solution"] = 10  # +5 * 15% = +0.75
    assert weighted_overall(scores) == 5.8  # 5.75 rounds to 5.8
    assert weighted_overall({k: 99 for k in WEIGHTS}) == 10.0  # clamped


def test_claim_reliability_missing_is_neutral_not_negative():
    score, status, _ = claim_reliability([])
    assert score == 6.0 and status == "missing"
    unverifiable = [{"kind": "claim", "status": EvidenceStatus.UNVERIFIABLE}] * 3
    assert claim_reliability(unverifiable)[0] == 6.0
    contradicted = [{"kind": "claim", "status": EvidenceStatus.CONTRADICTED}]
    s, st, _ = claim_reliability(contradicted)
    assert s == 1.0 and st == "negative"
    verified = [{"kind": "claim", "status": EvidenceStatus.VERIFIED}] * 2
    assert claim_reliability(verified)[:2] == (10.0, "strong")


def test_similarity_bands_and_mapping():
    assert band_for(10) == "low" and band_for(30) == "low"
    assert band_for(45) == "moderate" and band_for(70) == "high" and band_for(81) == "very_high"
    assert cosine_to_score(0.5) == 0.0
    assert cosine_to_score(0.99) == 100.0
    assert cosine_to_score(0.80) <= 30          # measured: unrelated pitches → low
    assert band_for(cosine_to_score(0.938)) == "very_high"  # measured: near-duplicate idea
    assert 40 < cosine_to_score(0.87) < 60


@pytest.mark.parametrize("text,ok", [
    ("", False),
    ("asdf " * 40, False),
    ("1234567890 !!!! #### " * 20, False),
    ("We are building a marketplace that connects small farmers directly with restaurants. Farmers list produce, "
     "restaurants order daily, and we handle logistics through local partners. We charge a 10 percent commission on each order "
     "and have 40 restaurants on a waitlist in Pune.", True),
])
def test_heuristic_spam_filter(text, ok):
    assert heuristic_check(text)[0] is ok


def test_pdf_reflow_joins_word_per_line_output():
    raw = "Business Concept\nThe business aims to provide\n\nwater\n\nbottles\n\nto\n\nhotels.\nTarget Market\n● Hotels"
    out = reflow_pdf_text(raw)
    assert "The business aims to provide water bottles to hotels." in out
    assert "\nTarget Market" in out and "● Hotels" in out


def test_upload_validation():
    with pytest.raises(ExtractionError):
        validate_upload("deck.pdf", b"")
    with pytest.raises(ExtractionError):
        validate_upload("deck.pdf", b"not a pdf")
    with pytest.raises(ExtractionError):
        extract_text("deck.ppt", b"x" * 100)
    with pytest.raises(ExtractionError):
        extract_text("short.txt", b"too short")
    assert "marketplace" in extract_text("p.txt", ("We run a marketplace for used textbooks. " * 5).encode())


def _pitch(industry="Fintech", stage="Seed", ask=None):
    return SimpleNamespace(
        analysis={"industry_normalized": industry.lower(), "funding_ask_usd": ask},
        startup=SimpleNamespace(industry=industry, stage=stage),
        embedding=None,
    )


def test_investor_matching_prefers_sector_and_stage_fit():
    fintech_seed = SimpleNamespace(sectors=["Fintech", "SaaS"], stages=["Pre-seed", "Seed"], check_size_min=100000, check_size_max=1000000, thesis_embedding=None)
    climate = SimpleNamespace(sectors=["Climate / Cleantech"], stages=["Series A"], check_size_min=None, check_size_max=None, thesis_embedding=None)
    p = _pitch(ask=750000)
    good, reasons = score_investor(fintech_seed, p)
    bad, _ = score_investor(climate, p)
    assert good > bad
    assert good >= 70 and any("Fintech" in r for r in reasons)
    assert bad == 0  # sector mismatch is a hard filter
    # same stage & check size but wrong sector must still be excluded
    climate_seed = SimpleNamespace(sectors=["Climate / Cleantech"], stages=["Seed"], check_size_min=100000, check_size_max=1000000, thesis_embedding=None)
    assert score_investor(climate_seed, p)[0] == 0
    agnostic = SimpleNamespace(sectors=[], stages=["Seed"], check_size_min=None, check_size_max=None, thesis_embedding=None)
    assert 30 <= score_investor(agnostic, p)[0] < good


def test_meeting_link_and_ics():
    link = create_meeting_link("Acme x Investor", datetime(2030, 1, 1, 10, tzinfo=timezone.utc), 30, ["a@x.com"])
    assert link.url.startswith("https://meet.jit.si/PitchScreen-") and len(link.url) > 40
    ics = build_ics(uid="u1", title="Intro, call", start=datetime(2030, 1, 1, 10, tzinfo=timezone.utc), minutes=30,
                    url=link.url, description="d", organizer="o@x.com", attendees=["a@x.com", "b@x.com"])
    assert "DTSTART:20300101T100000Z" in ics and "DTEND:20300101T103000Z" in ics
    assert "SUMMARY:Intro\\, call" in ics and ics.count("ATTENDEE") == 2


def test_hosted_database_urls_and_origins_are_normalized():
    from app.core.config import Settings

    for url in ("postgres://u:p@h/db?sslmode=require", "postgresql://u:p@h/db?sslmode=require", "postgresql+psycopg2://u:p@h/db?sslmode=require"):
        assert Settings(DATABASE_URL=url).DATABASE_URL == "postgresql+psycopg2://u:p@h/db?sslmode=require"
    s = Settings(CORS_ORIGINS="https://a.vercel.app/, https://b.app", FRONTEND_URL="https://a.vercel.app/")
    assert s.cors_origins == ["https://a.vercel.app", "https://b.app"] and s.FRONTEND_URL == "https://a.vercel.app"


# ------------------------------------------------------------------ picture-only decks
def _png(w=1200, h=700, color=(40, 90, 200), fmt="PNG"):
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, fmt)
    return buf.getvalue()


def _pdf(*pages):
    """Pages: "image" (full-page picture), "" (blank) or text."""
    import io

    from PIL import Image
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    out = PdfWriter()
    for i, page in enumerate(pages):
        if page == "image":
            buf = io.BytesIO()
            Image.new("RGB", (1200, 700), (i * 10, 90, 200)).save(buf, "PDF")
            out.add_page(PdfReader(buf).pages[0])
            continue
        p = out.add_blank_page(800, 450)
        if page:
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F1 12 Tf 20 400 Td ({page}) Tj ET".encode())
            font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                     NameObject("/BaseFont"): NameObject("/Helvetica")})
            p[NameObject("/Contents")] = out._add_object(stream)
            p[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    buf = io.BytesIO()
    out.write(buf)
    return buf.getvalue()


LONG = "We sell refillable water bottles to hotels across India and charge a monthly fee per room, with 40 percent margins today."


def _record(tmp_path, data, name="deck.pdf", written=None):
    from app.services.extraction import build_text, parse_document
    from app.services.slide_reader import plan_reading

    path = tmp_path / name
    path.write_bytes(data)
    parsed = parse_document(name, data)
    doc = SimpleNamespace(id=1, original_filename=name, storage_path=str(path), extracted_text=build_text(parsed),
                          extracted_chars=0, ocr=plan_reading(parsed))
    pitch = SimpleNamespace(documents=[doc], pitch_text=written, extracted_text=None, status_detail=None)
    return pitch, doc


DB = SimpleNamespace(commit=lambda: None)


def _fake_reader(monkeypatch, fn):
    """Replace Gemini; `fn(call_number, page_count)` returns {position: text} or raises."""
    from app.services import slide_reader

    calls = []

    def fake(attachments, count):
        calls.append(count)
        return fn(len(calls), count)

    monkeypatch.setattr(slide_reader, "_read_batch", fake)
    monkeypatch.setattr(slide_reader, "PARALLEL_BATCHES", 1)
    return calls


def test_only_picture_pages_are_sent_to_ai():
    from app.services.extraction import parse_document

    assert parse_document("d.pdf", _pdf(LONG, "image", "", "Thank you", "image")).targets == {2: 2, 5: 5}
    assert parse_document("d.pdf", _pdf(LONG)).targets == {}


def test_blank_pdf_is_rejected_at_upload():
    from app.api.routes.pitches import _inspect

    with pytest.raises(ExtractionError):
        _inspect("blank.pdf", _pdf("", ""))
    text, reading = _inspect("canva.pdf", _pdf("image", "image"))
    assert text == "" and reading["status"] == "pending" and reading["keys"] == [1, 2]
    assert _inspect("text.pdf", _pdf(LONG))[1] is None


def test_mixed_deck_is_merged_in_page_order(tmp_path, monkeypatch):
    from app.services.slide_reader import read_pending_documents

    _fake_reader(monkeypatch, lambda n, count: {1: "MARKET SIZE\n70% of hotels", 2: "TEAM"})
    pitch, doc = _record(tmp_path, _pdf("image", LONG, "image"))
    read_pending_documents(DB, pitch)
    t = pitch.extracted_text
    assert t.index("MARKET SIZE") < t.index("refillable") < t.index("TEAM") and "[Page 3]\nTEAM" in t
    assert doc.ocr["status"] == "done" and doc.extracted_chars == len(doc.extracted_text)


def test_missed_and_skipped_pages_are_reported(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.services.slide_reader import read_pending_documents, reading_summary

    monkeypatch.setattr(settings, "OCR_MAX_PAGES", 3)
    calls = _fake_reader(monkeypatch, lambda n, count: {1: LONG, 3: "Pricing"} if n == 1 else {})
    pitch, doc = _record(tmp_path, _pdf(*["image"] * 5))
    read_pending_documents(DB, pitch)
    assert calls == [3, 1]  # the page left out of the batch is tried once more alone
    s = reading_summary(doc.ocr)
    assert (s["status"], s["missed"], s["skipped"], s["read"], s["total"]) == ("partial", [2], [4, 5], 2, 3)


def test_quota_error_keeps_progress_for_the_retry(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.services.ai.client import AIQuotaError
    from app.services.slide_reader import read_pending_documents

    monkeypatch.setattr(settings, "OCR_BATCH_PAGES", 2)

    def quota_on_second(n, count):
        if n == 2:
            raise AIQuotaError("quota")
        return {i: f"{LONG} {n}" for i in range(1, count + 1)}

    calls = _fake_reader(monkeypatch, quota_on_second)
    pitch, doc = _record(tmp_path, _pdf(*["image"] * 4))
    with pytest.raises(AIQuotaError):
        read_pending_documents(DB, pitch)
    assert doc.ocr["status"] == "pending" and sorted(doc.ocr["text"]) == ["1", "2"]
    read_pending_documents(DB, pitch)
    assert calls == [2, 2, 2] and doc.ocr["status"] == "done"


def test_unreadable_or_lost_documents_ask_for_a_new_file(tmp_path, monkeypatch):
    from app.services.slide_reader import UnreadableDocumentError, read_pending_documents

    _fake_reader(monkeypatch, lambda n, count: {i: "" for i in range(1, count + 1)})
    pitch, doc = _record(tmp_path, _pdf("image"))
    with pytest.raises(UnreadableDocumentError):
        read_pending_documents(DB, pitch)
    assert doc.ocr["status"] == "failed"
    pitch, _ = _record(tmp_path, _pdf("image"), written=LONG)
    read_pending_documents(DB, pitch)  # a written pitch is enough to continue
    pitch, doc = _record(tmp_path, _pdf("image"))
    (tmp_path / "deck.pdf").unlink()
    with pytest.raises(UnreadableDocumentError, match="upload your pitch deck again"):
        read_pending_documents(DB, pitch)


def test_images_in_powerpoint_and_word_are_found():
    import io

    import docx
    from pptx import Presentation

    from app.services.extraction import build_text, parse_document

    prs = Presentation()
    logo = _png(400, 200, (1, 2, 3))
    for color in ((9, 9, 9), (200, 0, 0)):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.shapes.add_picture(io.BytesIO(_png(color=color)), 0, 0)
        slide.shapes.add_picture(io.BytesIO(logo), 0, 0)
        slide.shapes.add_picture(io.BytesIO(_png(32, 32)), 0, 0)
    buf = io.BytesIO()
    prs.save(buf)
    p = parse_document("d.pptx", buf.getvalue())
    assert p.targets == {1: 1, 2: 1, 3: 2}  # repeated logo once, icon ignored
    assert build_text(p, {1: "Hello", 3: "World"}) == "[Slide 1]\nHello\n\n[Slide 2]\nWorld"

    d = docx.Document()
    d.add_paragraph(LONG)
    d.add_picture(io.BytesIO(_png(fmt="BMP")))
    buf = io.BytesIO()
    d.save(buf)
    p = parse_document("d.docx", buf.getvalue())
    assert p.targets == {1: 1} and p.build([1])[0][1] == "image/png"
    assert build_text(p, {1: "Chart"}) == f"{LONG}\n\n[Image 1]\nChart"


def test_merge_does_not_repeat_or_drop_lines():
    from app.services.extraction import merge_section

    merged = merge_section(LONG + "\nRevenue 1700 lakhs", LONG + "\n70%\nBottle price Rs.55")
    assert merged.count("refillable") == 1 and "70%" in merged and "Bottle price Rs.55" in merged


def test_slide_reader_maps_ai_reply_to_pages(monkeypatch):
    from app.services import slide_reader

    seen = {}

    def fake(prompt, **kw):
        seen.update(kw)
        return {"pages": [{"page": "2", "text": "B"}, {"page": 1, "text": None}, {"page": 9, "text": "x"}, "junk"]}

    monkeypatch.setattr(slide_reader, "generate_json", fake)
    assert slide_reader._read_batch([(b"%PDF", "application/pdf")], 3) == {2: "B", 1: ""}
    assert seen["attachments"][0][1] == "application/pdf"
