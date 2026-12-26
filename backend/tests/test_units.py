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
