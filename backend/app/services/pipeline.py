"""Pitch processing pipeline, executed by background workers.

  submission ──process_submission──► read picture slides ─► validate ─► analyze ─► embed + similarity ─► questions ─► INTERVIEW
  interview done ──evaluate_submission──► research ─► RAG calibration ─► scoring ─► QUALIFIED / NEEDS_IMPROVEMENT
  qualified ──match_investors──► forward to matched investors (24h timers start)
  scheduler ──check_response_timeouts──► NO_RESPONSE + founder email (exactly once)
"""
from __future__ import annotations

import logging

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utcnow
from app.db.session import session_scope
from app.models import (
    CategoryScore,
    EvaluationReport,
    InvestorPitchMatch,
    MatchStatus,
    PitchStatus,
    PitchSubmission,
    ResearchFinding,
)
from app.services import interview as interview_svc
from app.services import research as research_svc
from app.services import similarity as similarity_svc
from app.services.ai.client import PROMPT_VERSION, AIError, AIQuotaError, last_model_used
from app.services.analysis import analyze_pitch, validate_pitch
from app.services.email import templates as tpl
from app.services.email.sender import OutgoingEmail, send_email
from app.services.matching import create_match, find_matches
from app.services.platform import audit, get_setting
from app.services.scoring import score_pitch
from app.services.slide_reader import UnreadableDocumentError, read_pending_documents
from app.worker.queue import enqueue, handler

log = logging.getLogger(__name__)


UNREADABLE_DOCUMENT = "unreadable_document"  # status_detail of a failure that a retry cannot fix


def _startup_dict(p: PitchSubmission) -> dict:
    s = p.startup
    return {"name": s.name, "industry": s.industry, "stage": s.stage, "website": s.website}


def _set_status(db: Session, pitch: PitchSubmission, status: str, detail: str | None = None) -> None:
    pitch.status = status
    pitch.status_detail = detail
    db.commit()


def _friendly_error(error: str) -> str:
    if "quota" in error.lower() or "429" in error:
        return "Our AI provider is temporarily over capacity. Your pitch is saved — please retry processing in a few minutes."
    return "Something went wrong while processing your pitch. Your submission is saved and you can retry."


def _mark_failed(payload: dict, error: str) -> None:
    with session_scope() as db:
        pitch = db.get(PitchSubmission, payload["pitch_id"])
        if pitch and pitch.status not in (PitchStatus.QUALIFIED, PitchStatus.NEEDS_IMPROVEMENT, PitchStatus.INVALID):
            pitch.status = PitchStatus.FAILED
            pitch.error_message = _friendly_error(error)
            pitch.status_detail = "failed_during:" + (payload.get("stage") or "processing")


# ------------------------------------------------------------------ stage 1
@handler("process_submission", on_failure=_mark_failed)
def process_submission(payload: dict) -> None:
    with session_scope() as db:
        pitch = db.get(PitchSubmission, payload["pitch_id"])
        if pitch is None or pitch.status not in (PitchStatus.SUBMITTED, PitchStatus.VALIDATING, PitchStatus.ANALYZING, PitchStatus.FAILED):
            return
        startup = _startup_dict(pitch)
        try:
            read_pending_documents(db, pitch)
        except UnreadableDocumentError as exc:
            pitch.error_message = str(exc)
            _set_status(db, pitch, PitchStatus.FAILED, UNREADABLE_DOCUMENT)
            audit(db, "pitch.unreadable", entity_type="pitch", entity_id=pitch.id)
            return
        text = pitch.full_text

        if not pitch.validation or not pitch.validation.get("is_valid"):
            _set_status(db, pitch, PitchStatus.VALIDATING, "Checking that the submission is a genuine, relevant pitch")
            result = validate_pitch(text, startup["name"], startup["industry"])
            pitch.validation = result
            if not result["is_valid"]:
                pitch.error_message = None
                _set_status(db, pitch, PitchStatus.INVALID, result["reason"])
                audit(db, "pitch.invalid", entity_type="pitch", entity_id=pitch.id, details={"category": result["category"]})
                return

        _set_status(db, pitch, PitchStatus.ANALYZING, "Reading the full pitch and analysing all 13 sections")
        analysis = analyze_pitch(text, startup)
        pitch.analysis = analysis
        pitch.anonymized_summary = analysis.get("anonymized_summary")
        pitch.funding_ask = pitch.funding_ask or analysis.get("funding_ask")
        db.commit()

        similar = []
        try:
            pitch.status_detail = "Comparing with historical pitches"
            similarity_svc.store_embedding(db, pitch)
            similar = similarity_svc.detect_similar(db, pitch)
            db.commit()
        except AIQuotaError:
            raise
        except Exception as exc:  # similarity is valuable but must not block the founder
            db.rollback()
            log.warning("similarity step failed for pitch %s: %s", pitch.id, exc)

        pitch = db.get(PitchSubmission, payload["pitch_id"])
        pitch.status_detail = "Preparing your investor interview"
        db.commit()
        if not pitch.questions:
            questions = interview_svc.generate_initial_questions(pitch, similar)
            interview_svc.persist_questions(db, pitch, questions)
        pitch.error_message = None
        _set_status(db, pitch, PitchStatus.INTERVIEW, None)
        audit(db, "pitch.interview_ready", entity_type="pitch", entity_id=pitch.id, details={"similar": len(similar)})


# ------------------------------------------------------------------ stage 2
@handler("evaluate_submission", on_failure=_mark_failed)
def evaluate_submission(payload: dict) -> None:
    with session_scope() as db:
        pitch = db.get(PitchSubmission, payload["pitch_id"])
        if pitch is None or pitch.status not in (PitchStatus.EVALUATING, PitchStatus.FAILED):
            return
        startup = _startup_dict(pitch)
        analysis = pitch.analysis or {}
        _set_status(db, pitch, PitchStatus.EVALUATING, "Researching and fact-checking key claims")

        # Research (idempotent: replace previous findings)
        db.query(ResearchFinding).filter(ResearchFinding.pitch_id == pitch.id).delete()
        context = analysis.get("one_line_description") or startup["name"]
        claims = research_svc.select_claims(analysis)
        try:
            verified = research_svc.verify_claims(claims, context)
        except AIError as exc:
            if isinstance(exc, AIQuotaError):
                raise
            verified = [{**c, "status": "unverifiable", "explanation": "Verification could not be completed.", "sources": [], "confidence": 0} for c in claims]
        competitors = research_svc.research_competitors(analysis, pitch.full_text + "\n" + "\n".join(q.answer.answer for q in pitch.questions if q.answer))
        for f in verified:
            db.add(ResearchFinding(pitch_id=pitch.id, kind="claim", claim=f["claim"], category=f.get("category"), status=f["status"],
                                   explanation=f.get("explanation"), sources=f.get("sources", []), confidence=f.get("confidence")))
        for c in competitors:
            db.add(ResearchFinding(pitch_id=pitch.id, kind="competitor", claim=c["name"], category="competition", status="verified",
                                   explanation=c["description"] + (" (mentioned by founder)" if c["mentioned_by_founder"] else " (not mentioned by founder)"),
                                   sources=c["sources"], confidence=None))
        pitch.status_detail = "Scoring against the investment rubric"
        db.commit()

        qa = []
        for q in pitch.questions:
            qa.append({
                "category": q.category, "question": q.question,
                "answer": q.answer.answer if q.answer else None,
                "assessment": q.answer.assessment if q.answer else "skipped",
                "contradiction": q.answer.contradiction if q.answer else None,
            })
        similar = [
            {"score": m.similarity_score, "band": m.band, "classification": m.classification, "summary": (m.comparison or {}).get("summary", "")}
            for m in pitch.similar_matches
        ]
        calibration = similarity_svc.retrieve_calibration_examples(db, pitch)
        result = score_pitch(
            pitch_text=pitch.full_text, startup=startup, analysis=analysis, qa=qa,
            findings=[{"kind": "claim", **f} for f in verified], competitors=competitors, similar=similar, calibration=calibration,
        )

        threshold = float(get_setting(db, "qualification_threshold"))
        qualified = result["overall_score"] >= threshold
        if pitch.report:
            db.delete(pitch.report)
            db.flush()
        report = EvaluationReport(
            pitch_id=pitch.id, overall_score=result["overall_score"], threshold=threshold,
            decision="qualified" if qualified else "needs_improvement",
            summary=result["summary"], score_explanation=result["score_explanation"],
            strengths=result["strengths"], weaknesses=result["weaknesses"], missing_information=result["missing_information"],
            risk_factors=result["risk_factors"], unsupported_claims=result["unsupported_claims"],
            recommendations=result["recommendations"], investor_summary=result["investor_summary"],
            model_name=last_model_used(), prompt_version=PROMPT_VERSION,
        )
        db.add(report)
        db.flush()
        for c in result["categories"]:
            db.add(CategoryScore(report_id=report.id, key=c["key"], label=c["label"], weight=c["weight"], score=c["score"],
                                 reasoning=c["reasoning"], evidence_status=c["evidence_status"]))
        pitch.final_score = result["overall_score"]
        pitch.evaluated_at = utcnow()
        pitch.error_message = None
        _set_status(db, pitch, PitchStatus.QUALIFIED if qualified else PitchStatus.NEEDS_IMPROVEMENT, None)
        audit(db, "pitch.evaluated", entity_type="pitch", entity_id=pitch.id, details={"score": result["overall_score"], "threshold": threshold})

        subject, html = tpl.founder_evaluation(
            founder_name=pitch.founder.full_name, startup_name=startup["name"], score=result["overall_score"], threshold=threshold,
            qualified=qualified, summary=result["summary"], recommendations=result["recommendations"], pitch_id=pitch.id,
        )
        send_email(db, OutgoingEmail(to=pitch.founder.email, subject=subject, html=html, template="founder_evaluation",
                                     pitch_id=pitch.id, dedupe_key=f"evaluation:{pitch.id}:{report.id}"))
        if qualified:
            enqueue(db, "match_investors", {"pitch_id": pitch.id})


# ------------------------------------------------------------------ stage 3
@handler("match_investors")
def match_investors(payload: dict) -> None:
    with session_scope() as db:
        pitch = db.get(PitchSubmission, payload["pitch_id"])
        if pitch is None or pitch.status != PitchStatus.QUALIFIED:
            return
        top_n = int(payload.get("top_n") or get_setting(db, "match_top_n"))
        hours = float(get_setting(db, "investor_response_hours"))
        matches = find_matches(db, pitch, top_n)
        startup = pitch.startup
        if not matches:
            subject, html = tpl.founder_no_match(founder_name=pitch.founder.full_name, startup_name=startup.name, pitch_id=pitch.id)
            send_email(db, OutgoingEmail(to=pitch.founder.email, subject=subject, html=html, template="founder_no_match",
                                         pitch_id=pitch.id, dedupe_key=f"nomatch:{pitch.id}:{len(pitch.investor_matches)}"))
            audit(db, "pitch.no_investor_match", entity_type="pitch", entity_id=pitch.id)
            return
        report = pitch.report
        for investor, score, reasons in matches:
            m = create_match(db, pitch, investor, score, reasons, hours)
            subject, html = tpl.investor_new_pitch(
                investor_name=investor.full_name, startup_name=startup.name, founder_name=pitch.founder.full_name,
                industry=startup.industry, stage=startup.stage, score=pitch.final_score,
                summary=report.investor_summary if report else {}, one_liner=(pitch.analysis or {}).get("one_line_description"),
                deadline=m.response_deadline, pitch_id=pitch.id,
            )
            send_email(db, OutgoingEmail(to=investor.email, subject=subject, html=html, template="investor_new_pitch",
                                         pitch_id=pitch.id, match_id=m.id, dedupe_key=f"forward:{m.id}"))
            audit(db, "pitch.forwarded", entity_type="match", entity_id=m.id, details={"investor_id": investor.id, "score": score})
        subject, html = tpl.founder_forwarded(founder_name=pitch.founder.full_name, startup_name=startup.name,
                                              investor_count=len(matches), hours=hours, pitch_id=pitch.id)
        send_email(db, OutgoingEmail(to=pitch.founder.email, subject=subject, html=html, template="founder_forwarded", pitch_id=pitch.id))


# ------------------------------------------------------------------ scheduler
def check_response_timeouts() -> int:
    """Mark overdue forwards as NO_RESPONSE and notify founders exactly once. Returns count."""
    now = utcnow()
    with session_scope() as db:
        ids = [
            r[0]
            for r in db.query(InvestorPitchMatch.id)
            .filter(InvestorPitchMatch.status.in_(MatchStatus.AWAITING), InvestorPitchMatch.response_deadline <= now)
            .limit(200)
            .all()
        ]
    handled = 0
    for match_id in ids:
        with session_scope() as db:
            # Atomic compare-and-set: only one worker can win, and an investor response that
            # landed a moment earlier (status no longer AWAITING) cancels the timeout.
            res = db.execute(
                update(InvestorPitchMatch)
                .where(InvestorPitchMatch.id == match_id, InvestorPitchMatch.status.in_(MatchStatus.AWAITING),
                       InvestorPitchMatch.response_deadline <= now)
                .values(status=MatchStatus.NO_RESPONSE, timeout_notified_at=now)
            )
            if res.rowcount != 1:
                continue
            m = db.get(InvestorPitchMatch, match_id)
            pitch = m.pitch
            hours = (m.response_deadline - m.forwarded_at).total_seconds() / 3600
            firm = m.investor.investor_profile.firm_name if m.investor.investor_profile else None
            subject, html = tpl.founder_no_response(
                founder_name=pitch.founder.full_name, startup_name=pitch.startup.name,
                investor_label=f"An investor{f' from {firm}' if firm else ''}", hours=round(hours, 2), pitch_id=pitch.id,
            )
            send_email(db, OutgoingEmail(to=pitch.founder.email, subject=subject, html=html, template="founder_no_response",
                                         pitch_id=pitch.id, match_id=m.id, dedupe_key=f"no_response:{m.id}"))
            audit(db, "match.no_response", entity_type="match", entity_id=m.id)
            handled += 1
    if handled:
        log.info("marked %d investor forwards as no_response", handled)
    return handled
