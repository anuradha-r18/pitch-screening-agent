"""Historical pitch knowledge base: embeddings, similarity detection, comparative analysis and
retrieval of calibration examples (RAG) for scoring.

Privacy model:
* Only anonymized summaries/facets are embedded, compared or shown to the model — never another
  founder's raw deck, name, company or contact details.
* Founders never see details of other pitches (only that similar ideas exist + generic questions).
* A pitch is used as a *calibration example* for other evaluations only if its founder consented.
"""
from __future__ import annotations

import logging
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import is_postgres
from app.models import EvaluationReport, InvestorPitchMatch, MatchStatus, PitchEmbedding, PitchStatus, PitchSubmission, SimilarityMatch
from app.services.ai.client import SYSTEM_GUARD, embed_text, generate_json

log = logging.getLogger(__name__)

FACETS = [
    ("core_idea", "Core business idea"),
    ("problem", "Problem being solved"),
    ("solution", "Proposed solution"),
    ("product_functionality", "Product functionality"),
    ("target_customers", "Target customers"),
    ("business_model", "Business model"),
    ("market_industry", "Market and industry"),
    ("usp", "Unique selling proposition"),
]


def band_for(score: float) -> str:
    low, moderate, high = settings.similarity_bands
    if score <= low:
        return "low"
    if score <= moderate:
        return "moderate"
    if score <= high:
        return "high"
    return "very_high"


def cosine_to_score(cos: float) -> float:
    lo, hi = settings.SIMILARITY_COS_FLOOR, settings.SIMILARITY_COS_CEIL
    return round(max(0.0, min(100.0, (cos - lo) / (hi - lo) * 100.0)), 1)


def embedding_document(analysis: dict) -> str:
    f = analysis.get("facets") or {}
    lines = [analysis.get("anonymized_summary") or ""]
    for key, label in FACETS:
        if f.get(key):
            lines.append(f"{label}: {f[key]}")
    return "\n".join(lines)


def store_embedding(db: Session, pitch: PitchSubmission) -> PitchEmbedding:
    analysis = pitch.analysis or {}
    vec = embed_text(embedding_document(analysis))
    row = pitch.embedding or PitchEmbedding(pitch_id=pitch.id)
    row.embedding = vec
    row.industry = analysis.get("industry_normalized") or pitch.startup.industry
    row.summary_anonymized = analysis.get("anonymized_summary") or ""
    row.facets = analysis.get("facets") or {}
    pitch.embedding = row  # keep the relationship in sync (it may already be cached as None)
    db.add(row)
    db.flush()
    return row


def _nearest(db: Session, pitch: PitchSubmission, vec: list[float], k: int) -> list[tuple[PitchEmbedding, float]]:
    """Return [(embedding_row, cosine_similarity)] excluding the founder's own pitches."""
    base = (
        select(PitchEmbedding)
        .join(PitchSubmission, PitchSubmission.id == PitchEmbedding.pitch_id)
        .where(PitchSubmission.founder_id != pitch.founder_id)
        .where(PitchSubmission.startup_id != pitch.startup_id)
        .where(PitchSubmission.status.not_in([PitchStatus.INVALID]))
    )
    if is_postgres():
        from pgvector.sqlalchemy import Vector
        from sqlalchemy import Float, bindparam

        col = PitchEmbedding.__table__.c.embedding
        qvec = bindparam("qvec", vec, type_=Vector(settings.EMBEDDING_DIM))
        dist = col.op("<=>", return_type=Float)(qvec).label("d")
        q = base.add_columns(dist).order_by(dist).limit(k)
        return [(row, 1.0 - float(d)) for row, d in db.execute(q).all()]
    # Fallback (SQLite/dev): brute force in Python.
    rows = db.execute(base).scalars().all()
    scored = []
    for r in rows:
        if r.embedding:
            dot = sum(a * b for a, b in zip(vec, r.embedding))
            na = math.sqrt(sum(a * a for a in vec)) or 1
            nb = math.sqrt(sum(b * b for b in r.embedding)) or 1
            scored.append((r, dot / (na * nb)))
    scored.sort(key=lambda x: -x[1])
    return scored[:k]


def compare_pitches(new: PitchEmbedding, old: PitchEmbedding) -> dict:
    def facet_block(e: PitchEmbedding) -> str:
        f = e.facets or {}
        return "\n".join(f"- {label}: {f.get(key) or 'not stated'}" for key, label in FACETS)

    prompt = f"""
Compare two anonymized startup ideas submitted to an investment screening platform.

NEW STARTUP (being evaluated now):
Summary: {new.summary_anonymized}
{facet_block(new)}

EARLIER STARTUP (from the historical database — keep it anonymous):
Summary: {old.summary_anonymized}
{facet_block(old)}

Score how similar they are on each facet from 0 (completely different) to 100 (identical).
Similar ideas are NOT plagiarism: different execution, market, technology or customer segment is meaningful differentiation.

Return JSON:
{{
  "facet_scores": {{{", ".join(f'"{k}": <0-100>' for k, _ in FACETS)}}},
  "overall_similarity": <0-100>,
  "classification": "highly_similar | partially_similar | different | similar_with_differentiation",
  "similarities": ["..."],
  "solution_differences": ["..."],
  "business_model_differences": ["..."],
  "target_audience_differences": ["..."],
  "product_feature_differences": ["..."],
  "potential_competitive_advantages": ["<advantages the NEW startup may have>"],
  "innovation_areas": ["<where the NEW startup appears to innovate>"],
  "summary": "<2-3 sentence neutral comparison, no identifying details>",
  "differentiation_questions": ["<question for the NEW founder that probes differentiation without revealing anything identifying about the earlier startup>"]
}}
"""
    return generate_json(prompt, system=SYSTEM_GUARD, what="compare")


def detect_similar(db: Session, pitch: PitchSubmission, k: int = 5, compare_top: int = 2) -> list[SimilarityMatch]:
    """Find, score, classify and persist similar historical pitches."""
    emb = pitch.embedding
    if emb is None or emb.embedding is None:
        return []
    db.query(SimilarityMatch).filter(SimilarityMatch.pitch_id == pitch.id).delete()
    results: list[SimilarityMatch] = []
    for i, (other, cos) in enumerate(_nearest(db, pitch, emb.embedding, k)):
        emb_score = cosine_to_score(cos)
        if emb_score < settings.SIMILARITY_MIN_REPORT:
            continue
        comparison = None
        score = emb_score
        classification = None
        if i < compare_top:
            try:
                comparison = compare_pitches(emb, other)
                llm_score = float(comparison.get("overall_similarity") or emb_score)
                score = round(0.6 * emb_score + 0.4 * llm_score, 1)
                classification = comparison.get("classification")
            except Exception as exc:  # degrade: keep the embedding-only score
                log.warning("comparison failed for pitch %s vs %s: %s", pitch.id, other.pitch_id, exc)
        comparison = comparison or {}
        comparison["embedding_similarity"] = emb_score
        comparison["cosine"] = round(cos, 4)
        if score < settings.SIMILARITY_MIN_REPORT:
            continue
        m = SimilarityMatch(
            pitch_id=pitch.id,
            similar_pitch_id=other.pitch_id,
            similarity_score=score,
            band=band_for(score),
            classification=classification or ("highly_similar" if score > 80 else "partially_similar"),
            comparison=comparison,
        )
        db.add(m)
        results.append(m)
    db.flush()
    return results


def similar_outcomes(db: Session, pitch_id: int) -> dict:
    """For investors: was the earlier similar pitch qualified, did it get investor interest?"""
    report = db.query(EvaluationReport).filter_by(pitch_id=pitch_id).first()
    matches = db.query(InvestorPitchMatch).filter_by(pitch_id=pitch_id).all()
    return {
        "qualified": bool(report and report.decision == "qualified"),
        "score": report.overall_score if report else None,
        "investor_interest": any(m.status in (MatchStatus.ACCEPTED, MatchStatus.MEETING_SCHEDULED) for m in matches),
        "forwarded_to_investors": len(matches),
    }


def retrieve_calibration_examples(db: Session, pitch: PitchSubmission, k: int = 3) -> list[dict]:
    """RAG: similar, already-evaluated, consented pitches with their scores and real investor outcomes."""
    emb = pitch.embedding
    if emb is None or emb.embedding is None:
        return []
    out = []
    for other, cos in _nearest(db, pitch, emb.embedding, k * 4):
        sub = db.get(PitchSubmission, other.pitch_id)
        if not sub or not sub.consent_to_learning or not sub.report:
            continue
        outcome = similar_outcomes(db, sub.id)
        out.append(
            {
                "summary": other.summary_anonymized,
                "overall_score": sub.report.overall_score,
                "category_scores": {c.key: c.score for c in sub.report.category_scores},
                "decision": sub.report.decision,
                "investor_interest": outcome["investor_interest"],
                "similarity": cosine_to_score(cos),
            }
        )
        if len(out) >= k:
            break
    return out
