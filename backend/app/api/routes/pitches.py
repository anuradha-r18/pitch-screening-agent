from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, selectinload

from app.api.deps import founder_only, get_current_user, get_owned_pitch, ip_of
from app.api.serializers import (
    analysis_out,
    finding_out,
    match_for_founder,
    pitch_summary,
    question_out,
    report_out,
    similarity_for_founder,
    startup_out,
)
from app.core.ratelimit import limiter
from app.db.session import get_db
from app.models import InvestorPitchMatch, MatchStatus, PitchStatus, PitchSubmission, Role, Startup, UploadedDocument, User
from app.services.extraction import ExtractionError, build_text, parse_document, require_text, store_file, validate_upload
from app.services.pipeline import UNREADABLE_DOCUMENT
from app.services.platform import audit
from app.services.slide_reader import combine_documents, plan_reading, reading_summary
from app.worker.queue import enqueue

router = APIRouter(prefix="/api", tags=["pitches"])

STAGES = ["Idea", "Pre-seed", "Seed", "Series A", "Series B", "Series C+", "Growth"]
MAX_FILES = 3


@router.get("/meta")
def meta():
    return {
        "stages": STAGES,
        "industries": ["Fintech", "Edtech", "Healthtech", "SaaS", "AI / ML", "E-commerce", "Consumer", "Food & Beverage",
                       "Climate / Cleantech", "Agritech", "Logistics", "Mobility", "Deeptech", "Gaming", "Media", "Real estate",
                       "HR tech", "Legal tech", "Cybersecurity", "Biotech", "Other"],
        "accepted_files": [".pdf", ".pptx", ".docx", ".txt", ".md"],
    }


@router.get("/startups")
def my_startups(user: User = Depends(founder_only), db: Session = Depends(get_db)):
    return [startup_out(s) for s in db.query(Startup).filter(Startup.founder_id == user.id).order_by(Startup.created_at.desc())]


def _inspect(filename: str, data: bytes) -> tuple[str, Optional[dict]]:
    """Text layer, plus the plan for pages the worker must read with AI (None if there are none)."""
    validate_upload(filename, data)
    parsed = parse_document(filename, data)
    text, reading = build_text(parsed), plan_reading(parsed)
    return (text if reading else require_text(text)), reading


async def _read_documents(files: list[UploadFile]) -> list[tuple[UploadFile, bytes, str, Optional[dict]]]:
    out = []
    for f in files:
        if not f or not f.filename:
            continue
        data = await f.read()
        try:
            text, reading = await run_in_threadpool(_inspect, f.filename, data)
        except ExtractionError as exc:
            raise HTTPException(422, f"{f.filename}: {exc}")
        out.append((f, data, text, reading))
    return out


def _create_submission(db: Session, *, user: User, startup: Startup, pitch_text: str, funding_ask: Optional[str],
                       consent: bool, docs, previous: PitchSubmission | None,
                       reuse_text: Optional[str] = None) -> PitchSubmission:
    extracted = combine_documents([(f.filename, text) for f, _, text, _ in docs]) if docs else reuse_text
    combined_len = len((pitch_text or "").strip()) + len(extracted or "")
    if combined_len < 80 and not any(reading for *_, reading in docs):
        raise HTTPException(422, "Please write a pitch description or upload a pitch document (deck, business plan).")
    pitch = PitchSubmission(
        startup_id=startup.id, founder_id=user.id, version=(previous.version + 1) if previous else 1,
        previous_version_id=previous.id if previous else None, pitch_text=(pitch_text or "").strip() or None,
        extracted_text=extracted, funding_ask=(funding_ask or "").strip() or None, consent_to_learning=consent,
        status=PitchStatus.SUBMITTED, status_detail="Queued for AI screening",
    )
    db.add(pitch)
    db.flush()
    for f, data, text, reading in docs:
        stored = store_file(f.filename, data)
        db.add(UploadedDocument(pitch_id=pitch.id, original_filename=f.filename[:300], content_type=f.content_type,
                                size_bytes=stored.size, sha256=stored.sha256, storage_path=stored.path, extracted_chars=len(text),
                                extracted_text=text, ocr=reading))
    if previous:
        previous.status = PitchStatus.SUPERSEDED if previous.status in (PitchStatus.NEEDS_IMPROVEMENT, PitchStatus.INVALID, PitchStatus.FAILED) else previous.status
    enqueue(db, "process_submission", {"pitch_id": pitch.id, "stage": "processing"}, max_attempts=5)
    return pitch


@router.post("/pitches", status_code=201)
async def submit_pitch(
    request: Request,
    startup_id: Optional[int] = Form(None),
    startup_name: Optional[str] = Form(None),
    industry: Optional[str] = Form(None),
    stage: Optional[str] = Form(None),
    website: Optional[str] = Form(None),
    country: Optional[str] = Form(None),
    pitch_text: str = Form(""),
    funding_ask: Optional[str] = Form(None),
    consent_to_learning: bool = Form(False),
    files: list[UploadFile] = File(default=[]),
    user: User = Depends(founder_only),
    db: Session = Depends(get_db),
):
    limiter.check(f"submit:{user.id}", 15, 86400)
    if len([f for f in files if f and f.filename]) > MAX_FILES:
        raise HTTPException(422, f"Upload at most {MAX_FILES} documents.")
    if startup_id:
        startup = db.get(Startup, startup_id)
        if startup is None or startup.founder_id != user.id:
            raise HTTPException(404, "Startup not found")
    else:
        if not (startup_name and industry and stage):
            raise HTTPException(422, "Startup name, industry and stage are required.")
        if stage not in STAGES:
            raise HTTPException(422, f"Stage must be one of: {', '.join(STAGES)}")
        site = (website or "").strip() or None
        if site and not site.startswith(("http://", "https://")):
            site = "https://" + site
        startup = Startup(founder_id=user.id, name=startup_name.strip()[:200], industry=industry.strip()[:100], stage=stage,
                          website=site, country=(country or "").strip() or None)
        db.add(startup)
        db.flush()
    docs = await _read_documents(files)
    pitch = _create_submission(db, user=user, startup=startup, pitch_text=pitch_text, funding_ask=funding_ask,
                               consent=consent_to_learning, docs=docs, previous=None)
    audit(db, "pitch.submitted", actor_id=user.id, entity_type="pitch", entity_id=pitch.id, ip=ip_of(request),
          details={"documents": len(docs)})
    db.commit()
    return pitch_summary(pitch)


@router.post("/pitches/{pitch_id}/resubmit", status_code=201)
async def resubmit_pitch(
    pitch_id: int,
    request: Request,
    pitch_text: str = Form(""),
    funding_ask: Optional[str] = Form(None),
    consent_to_learning: bool = Form(False),
    stage: Optional[str] = Form(None),
    files: list[UploadFile] = File(default=[]),
    user: User = Depends(founder_only),
    db: Session = Depends(get_db),
):
    limiter.check(f"submit:{user.id}", 15, 86400)
    previous = get_owned_pitch(pitch_id, db, user)
    if previous.status in PitchStatus.PROCESSING or previous.status == PitchStatus.INTERVIEW:
        raise HTTPException(409, "This pitch is still being processed. Finish the current evaluation first.")
    newer = db.query(PitchSubmission).filter(PitchSubmission.previous_version_id == previous.id).first()
    if newer:
        raise HTTPException(409, f"A newer version (v{newer.version}) already exists. Resubmit from the latest version.")
    if stage:
        if stage not in STAGES:
            raise HTTPException(422, "Invalid stage")
        previous.startup.stage = stage
    docs = await _read_documents(files)
    if not docs and not pitch_text.strip():
        pitch_text = previous.pitch_text or ""
    pitch = _create_submission(db, user=user, startup=previous.startup, pitch_text=pitch_text, funding_ask=funding_ask or previous.funding_ask,
                               consent=consent_to_learning, docs=docs, previous=previous,
                               reuse_text=previous.extracted_text)  # kept when no new file is attached
    audit(db, "pitch.resubmitted", actor_id=user.id, entity_type="pitch", entity_id=pitch.id, ip=ip_of(request),
          details={"previous": previous.id})
    db.commit()
    return pitch_summary(pitch)


@router.get("/pitches")
def my_pitches(user: User = Depends(founder_only), db: Session = Depends(get_db)):
    q = db.query(PitchSubmission).options(selectinload(PitchSubmission.startup), selectinload(PitchSubmission.investor_matches))
    if user.role != Role.ADMIN:
        q = q.filter(PitchSubmission.founder_id == user.id)
    out = []
    for p in q.order_by(PitchSubmission.created_at.desc()).limit(200):
        d = pitch_summary(p)
        d["investor_statuses"] = [m.status for m in p.investor_matches]
        out.append(d)
    return out


@router.get("/pitches/{pitch_id}")
def pitch_detail(pitch_id: int, user: User = Depends(founder_only), db: Session = Depends(get_db)):
    p = get_owned_pitch(pitch_id, db, user)
    newer = db.query(PitchSubmission.id, PitchSubmission.version).filter(PitchSubmission.previous_version_id == p.id).first()
    versions = db.query(PitchSubmission).filter(PitchSubmission.startup_id == p.startup_id).order_by(PitchSubmission.version).all()
    return {
        **pitch_summary(p),
        "pitch_text": p.pitch_text,
        "funding_ask": p.funding_ask,
        "consent_to_learning": p.consent_to_learning,
        "validation": p.validation,
        "analysis": analysis_out(p.analysis),
        "documents": [{"id": d.id, "filename": d.original_filename, "size_bytes": d.size_bytes, "extracted_chars": d.extracted_chars,
                       "reading": reading_summary(d.ocr)} for d in p.documents],
        "questions": [question_out(q) for q in p.questions],
        "report": report_out(p.report),
        "findings": [finding_out(f) for f in p.findings],
        "similarity": similarity_for_founder(p.similar_matches),
        "investor_matches": [match_for_founder(m) for m in p.investor_matches],
        "can_retry": p.status == PitchStatus.FAILED and p.status_detail != UNREADABLE_DOCUMENT,
        "can_rematch": p.status == PitchStatus.QUALIFIED and not any(m.status in MatchStatus.AWAITING for m in p.investor_matches),
        "newer_version": {"id": newer[0], "version": newer[1]} if newer else None,
        "versions": [{"id": v.id, "version": v.version, "status": v.status, "final_score": v.final_score, "created_at": v.created_at.isoformat()} for v in versions],
    }


@router.post("/pitches/{pitch_id}/retry")
def retry_processing(pitch_id: int, request: Request, user: User = Depends(founder_only), db: Session = Depends(get_db)):
    p = get_owned_pitch(pitch_id, db, user)
    if p.status != PitchStatus.FAILED:
        raise HTTPException(409, "Only failed pitches can be retried.")
    if p.status_detail == UNREADABLE_DOCUMENT:
        raise HTTPException(409, "This document can't be read. Please resubmit with a new file or paste your pitch as text.")
    stage = "evaluate" if (p.status_detail or "").endswith("evaluate") or p.interview_completed_at else "processing"
    if stage == "evaluate":
        p.status = PitchStatus.EVALUATING
        enqueue(db, "evaluate_submission", {"pitch_id": p.id, "stage": "evaluate"}, max_attempts=5)
    else:
        p.status = PitchStatus.SUBMITTED
        enqueue(db, "process_submission", {"pitch_id": p.id, "stage": "processing"}, max_attempts=5)
    p.error_message = None
    p.status_detail = "Queued for retry"
    audit(db, "pitch.retry", actor_id=user.id, entity_type="pitch", entity_id=p.id, ip=ip_of(request))
    db.commit()
    return pitch_summary(p)


@router.post("/pitches/{pitch_id}/rematch")
def request_rematch(pitch_id: int, request: Request, user: User = Depends(founder_only), db: Session = Depends(get_db)):
    """Founder asks to submit a qualified pitch to other investors (e.g. after no response / decline)."""
    p = get_owned_pitch(pitch_id, db, user)
    if p.status != PitchStatus.QUALIFIED:
        raise HTTPException(409, "Only qualified pitches can be sent to investors.")
    if any(m.status in MatchStatus.AWAITING for m in p.investor_matches):
        raise HTTPException(409, "Your pitch is still within an investor's response window.")
    limiter.check(f"rematch:{p.id}", 3, 86400)
    enqueue(db, "match_investors", {"pitch_id": p.id})
    audit(db, "pitch.rematch_requested", actor_id=user.id, entity_type="pitch", entity_id=p.id, ip=ip_of(request))
    db.commit()
    return {"ok": True, "message": "We're matching your pitch with additional investors."}


@router.get("/pitches/{pitch_id}/documents/{doc_id}")
def download_document(pitch_id: int, doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(UploadedDocument, doc_id)
    if doc is None or doc.pitch_id != pitch_id:
        raise HTTPException(404, "Document not found")
    pitch = doc.pitch
    allowed = user.role == Role.ADMIN or pitch.founder_id == user.id or (
        user.role == Role.INVESTOR and db.query(InvestorPitchMatch).filter_by(pitch_id=pitch_id, investor_id=user.id).first() is not None
    )
    if not allowed or not Path(doc.storage_path).exists():
        raise HTTPException(404, "Document not found")
    audit(db, "document.download", actor_id=user.id, entity_type="document", entity_id=doc.id)
    db.commit()
    return FileResponse(doc.storage_path, filename=doc.original_filename, media_type=doc.content_type or "application/octet-stream")
