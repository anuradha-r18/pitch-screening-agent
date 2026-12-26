"""Model → JSON shapes used by the frontend. Kept explicit so we never leak private fields."""
from __future__ import annotations

from app.models import (
    EvaluationReport,
    InterviewQuestion,
    InvestorPitchMatch,
    Meeting,
    PitchSubmission,
    ResearchFinding,
    SimilarityMatch,
    User,
)
from app.services.analysis import SECTION_LABELS
from app.services.scoring import CATEGORIES


def iso(dt):
    return dt.isoformat() if dt else None


def user_out(u: User) -> dict:
    d = {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "phone": u.phone, "created_at": iso(u.created_at)}
    if u.investor_profile:
        d["investor_profile"] = investor_profile_out(u.investor_profile)
    return d


def investor_profile_out(p) -> dict:
    return {
        "firm_name": p.firm_name, "title": p.title, "sectors": p.sectors or [], "stages": p.stages or [],
        "geographies": p.geographies or [], "check_size_min": p.check_size_min, "check_size_max": p.check_size_max,
        "thesis": p.thesis, "accepting_pitches": p.accepting_pitches, "max_pitches_per_week": p.max_pitches_per_week,
    }


def startup_out(s) -> dict:
    return {"id": s.id, "name": s.name, "industry": s.industry, "website": s.website, "stage": s.stage, "country": s.country}


def question_out(q: InterviewQuestion) -> dict:
    a = q.answer
    return {
        "id": q.id, "order": q.order_index, "question": q.question, "category": q.category, "rationale": q.rationale,
        "source": q.source, "parent_question_id": q.parent_question_id, "status": q.status,
        "answer": None if a is None else {
            "text": a.answer, "assessment": a.assessment, "notes": a.assessment_notes, "contradiction": a.contradiction,
            "created_at": iso(a.created_at),
        },
    }


def finding_out(f: ResearchFinding) -> dict:
    return {"id": f.id, "kind": f.kind, "claim": f.claim, "category": f.category, "status": f.status,
            "explanation": f.explanation, "sources": f.sources or [], "confidence": f.confidence}


def report_out(r: EvaluationReport | None) -> dict | None:
    if r is None:
        return None
    order = [k for k, _, _ in CATEGORIES]
    cats = sorted(r.category_scores, key=lambda c: order.index(c.key) if c.key in order else 99)
    return {
        "overall_score": r.overall_score, "threshold": r.threshold, "decision": r.decision, "summary": r.summary,
        "score_explanation": r.score_explanation, "strengths": r.strengths, "weaknesses": r.weaknesses,
        "missing_information": r.missing_information, "risk_factors": r.risk_factors,
        "unsupported_claims": r.unsupported_claims, "recommendations": r.recommendations,
        "investor_summary": r.investor_summary,
        "categories": [{"key": c.key, "label": c.label, "weight": c.weight, "score": c.score, "reasoning": c.reasoning,
                        "evidence_status": c.evidence_status, "weighted_contribution": round(c.score * c.weight / 100, 2)} for c in cats],
        "model_name": r.model_name, "prompt_version": r.prompt_version, "created_at": iso(r.created_at),
    }


def analysis_out(analysis: dict | None) -> dict | None:
    if not analysis:
        return None
    sections = analysis.get("sections") or {}
    return {
        "sections": [{"key": k, "label": label, **(sections.get(k) or {"status": "missing"})} for k, label in SECTION_LABELS.items()],
        "coverage": analysis.get("coverage"),
        "one_line_description": analysis.get("one_line_description"),
        "funding_ask": analysis.get("funding_ask"),
        "internal_inconsistencies": analysis.get("internal_inconsistencies") or [],
        "industry_normalized": analysis.get("industry_normalized"),
    }


def match_for_founder(m: InvestorPitchMatch) -> dict:
    prof = m.investor.investor_profile
    return {
        "id": m.id, "status": m.status, "investor_name": m.investor.full_name, "firm_name": prof.firm_name if prof else None,
        "forwarded_at": iso(m.forwarded_at), "response_deadline": iso(m.response_deadline), "responded_at": iso(m.responded_at),
        "decline_reason": m.decline_reason if m.status == "declined" else None,
        "meetings": [meeting_out(x) for x in m.meetings],
    }


def similarity_for_founder(matches: list[SimilarityMatch]) -> dict:
    """Founders only learn that similar ideas exist — never details of other founders' pitches."""
    if not matches:
        return {"count": 0, "highest_band": None}
    order = ["low", "moderate", "high", "very_high"]
    return {"count": len(matches), "highest_band": max((m.band for m in matches), key=order.index)}


def similarity_for_investor(m: SimilarityMatch, outcome: dict) -> dict:
    c = m.comparison or {}
    keys = ["similarities", "solution_differences", "business_model_differences", "target_audience_differences",
            "product_feature_differences", "potential_competitive_advantages", "innovation_areas", "facet_scores", "summary"]
    return {
        "similarity_score": m.similarity_score, "band": m.band, "classification": m.classification,
        "embedding_similarity": c.get("embedding_similarity"),
        "comparison": {k: c.get(k) for k in keys if c.get(k) is not None},
        "earlier_pitch": {  # anonymized outcome only
            "industry": m.similar_pitch.startup.industry if m.similar_pitch else None,
            "stage": m.similar_pitch.startup.stage if m.similar_pitch else None,
            "submitted_at": iso(m.similar_pitch.created_at) if m.similar_pitch else None,
            **outcome,
        },
    }


def pitch_summary(p: PitchSubmission) -> dict:
    return {
        "id": p.id, "version": p.version, "status": p.status, "status_detail": p.status_detail,
        "startup": startup_out(p.startup), "final_score": p.final_score, "created_at": iso(p.created_at),
        "evaluated_at": iso(p.evaluated_at), "error_message": p.error_message,
        "one_line_description": (p.analysis or {}).get("one_line_description"),
    }


def meeting_out(m: Meeting) -> dict:
    prof = m.investor.investor_profile if m.investor else None
    return {
        "id": m.id, "pitch_id": m.pitch_id, "status": m.status, "scheduled_start": iso(m.scheduled_start),
        "duration_minutes": m.duration_minutes, "timezone": m.timezone, "meeting_url": m.meeting_url, "provider": m.provider,
        "notes": m.notes, "investor_name": m.investor.full_name if m.investor else None, "firm_name": prof.firm_name if prof else None,
        "founder_name": m.founder.full_name if m.founder else None,
        "startup_name": m.pitch.startup.name if m.pitch else None, "created_at": iso(m.created_at),
    }
