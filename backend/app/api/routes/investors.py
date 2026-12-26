from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_investor_match, investor_only, ip_of
from app.api.serializers import (
    analysis_out,
    finding_out,
    investor_profile_out,
    iso,
    meeting_out,
    question_out,
    report_out,
    similarity_for_investor,
    startup_out,
)
from app.core.config import settings
from app.db.base import utcnow
from app.db.session import get_db
from app.models import InvestorDecision, InvestorPitchMatch, InvestorProfile, MatchStatus, Meeting, PitchSubmission, User
from app.services.ai.client import AIError, embed_text
from app.services.email import templates as tpl
from app.services.email.sender import Attachment, OutgoingEmail, send_email
from app.services.meetings import build_ics, create_meeting_link
from app.services.platform import audit
from app.services.similarity import similar_outcomes

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/investor", tags=["investor"])


class ProfileIn(BaseModel):
    firm_name: Optional[str] = Field(default=None, max_length=200)
    title: Optional[str] = Field(default=None, max_length=200)
    sectors: list[str] = Field(default_factory=list, max_length=30)
    stages: list[str] = Field(default_factory=list, max_length=10)
    geographies: list[str] = Field(default_factory=list, max_length=30)
    check_size_min: Optional[float] = Field(default=None, ge=0)
    check_size_max: Optional[float] = Field(default=None, ge=0)
    thesis: Optional[str] = Field(default=None, max_length=4000)
    accepting_pitches: bool = True
    max_pitches_per_week: int = Field(default=20, ge=1, le=500)


class DecisionIn(BaseModel):
    decision: Literal["accept", "decline"]
    note: Optional[str] = Field(default=None, max_length=2000)
    ai_feedback_rating: Optional[int] = Field(default=None, ge=1, le=5)


class MeetingIn(BaseModel):
    start: datetime  # ISO 8601; naive values are interpreted in `timezone`
    timezone: str = "UTC"
    duration_minutes: int = Field(default=30, ge=15, le=180)
    notes: Optional[str] = Field(default=None, max_length=2000)


# ------------------------------------------------------------------ profile
@router.get("/profile")
def get_profile(user: User = Depends(investor_only), db: Session = Depends(get_db)):
    p = db.query(InvestorProfile).filter_by(user_id=user.id).first()
    return investor_profile_out(p) if p else None


@router.put("/profile")
def update_profile(body: ProfileIn, user: User = Depends(investor_only), db: Session = Depends(get_db)):
    p = db.query(InvestorProfile).filter_by(user_id=user.id).first() or InvestorProfile(user_id=user.id)
    if body.check_size_min and body.check_size_max and body.check_size_min > body.check_size_max:
        raise HTTPException(422, "Minimum check size cannot exceed maximum.")
    thesis_changed = (body.thesis or "") != (p.thesis or "")
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    p.sectors = [s.strip() for s in body.sectors if s.strip()]
    p.stages = [s.strip() for s in body.stages if s.strip()]
    if thesis_changed or p.thesis_embedding is None:
        text = " ".join(filter(None, [body.thesis, "Sectors: " + ", ".join(p.sectors), "Stages: " + ", ".join(p.stages)]))
        try:
            p.thesis_embedding = embed_text(text) if text.strip() else None
        except AIError as exc:  # matching still works without the semantic component
            log.warning("thesis embedding failed: %s", exc)
    db.add(p)
    db.commit()
    return investor_profile_out(p)


# ------------------------------------------------------------------ pipeline
def _deal_card(m: InvestorPitchMatch) -> dict:
    p = m.pitch
    s = (p.report.investor_summary if p.report else None) or {}
    return {
        "match_id": m.id, "pitch_id": p.id, "status": m.status, "match_score": m.match_score, "match_reasons": m.match_reasons,
        "forwarded_at": iso(m.forwarded_at), "response_deadline": iso(m.response_deadline), "responded_at": iso(m.responded_at),
        "startup": startup_out(p.startup), "founder_name": p.founder.full_name, "score": p.final_score,
        "headline": s.get("headline") or (p.analysis or {}).get("one_line_description"),
        "similar_count": len(p.similar_matches),
        "next_meeting": iso(min((x.scheduled_start for x in m.meetings if x.status == "scheduled"), default=None)),
    }


@router.get("/pitches")
def list_pitches(status: Optional[str] = None, user: User = Depends(investor_only), db: Session = Depends(get_db)):
    q = (
        db.query(InvestorPitchMatch)
        .options(selectinload(InvestorPitchMatch.pitch).selectinload(PitchSubmission.startup),
                 selectinload(InvestorPitchMatch.pitch).selectinload(PitchSubmission.report),
                 selectinload(InvestorPitchMatch.meetings))
        .filter(InvestorPitchMatch.investor_id == user.id)
    )
    if status:
        q = q.filter(InvestorPitchMatch.status.in_(status.split(",")))
    return [_deal_card(m) for m in q.order_by(InvestorPitchMatch.forwarded_at.desc()).limit(300)]


@router.get("/stats")
def stats(user: User = Depends(investor_only), db: Session = Depends(get_db)):
    rows = db.query(InvestorPitchMatch.status, InvestorPitchMatch.pitch_id).filter(InvestorPitchMatch.investor_id == user.id).all()
    counts: dict[str, int] = {}
    for st, _ in rows:
        counts[st] = counts.get(st, 0) + 1
    upcoming = db.query(Meeting).filter(Meeting.investor_id == user.id, Meeting.status == "scheduled", Meeting.scheduled_start >= utcnow()).count()
    scores = [p.final_score for p in db.query(PitchSubmission).filter(PitchSubmission.id.in_([r[1] for r in rows])).all() if p.final_score]
    return {
        "total": len(rows),
        "awaiting_response": counts.get("forwarded", 0) + counts.get("viewed", 0),
        "accepted": counts.get("accepted", 0) + counts.get("meeting_scheduled", 0),
        "declined": counts.get("declined", 0),
        "no_response": counts.get("no_response", 0),
        "upcoming_meetings": upcoming,
        "average_score": round(sum(scores) / len(scores), 1) if scores else None,
    }


@router.get("/pitches/{pitch_id}")
def review_pitch(pitch_id: int, request: Request, user: User = Depends(investor_only), db: Session = Depends(get_db)):
    m = get_investor_match(pitch_id, db, user)
    p = db.get(PitchSubmission, pitch_id)
    if p is None:
        raise HTTPException(404, "Pitch not found")
    if m and m.investor_id == user.id and m.status == MatchStatus.FORWARDED:
        m.status = MatchStatus.VIEWED
        m.viewed_at = utcnow()
        audit(db, "match.viewed", actor_id=user.id, entity_type="match", entity_id=m.id, ip=ip_of(request))
        db.commit()
    return {
        "match": _deal_card(m) if m else None,
        "pitch": {
            "id": p.id, "version": p.version, "status": p.status, "created_at": iso(p.created_at), "pitch_text": p.pitch_text,
            "funding_ask": p.funding_ask, "startup": startup_out(p.startup),
            "founder": {"name": p.founder.full_name, "email": p.founder.email if m and m.status in MatchStatus.RESPONDED else None},
            "documents": [{"id": d.id, "filename": d.original_filename, "size_bytes": d.size_bytes} for d in p.documents],
            "extracted_text": p.extracted_text,
        },
        "analysis": analysis_out(p.analysis),
        "report": report_out(p.report),
        "questions": [question_out(q) for q in p.questions],
        "findings": [finding_out(f) for f in p.findings],
        "similar": [similarity_for_investor(s, similar_outcomes(db, s.similar_pitch_id)) for s in sorted(p.similar_matches, key=lambda s: -s.similarity_score)],
        "meetings": [meeting_out(x) for x in (m.meetings if m else [])],
        "decisions": [{"decision": d.decision, "note": d.note, "created_at": iso(d.created_at)} for d in (m.decisions if m else [])],
    }


def _own_match(pitch_id: int, db: Session, user: User) -> InvestorPitchMatch:
    m = db.query(InvestorPitchMatch).filter_by(pitch_id=pitch_id, investor_id=user.id).first()
    if m is None:
        raise HTTPException(404, "Pitch not found")
    return m


@router.post("/pitches/{pitch_id}/decision")
def decide(pitch_id: int, body: DecisionIn, request: Request, user: User = Depends(investor_only), db: Session = Depends(get_db)):
    m = _own_match(pitch_id, db, user)
    if m.status == MatchStatus.MEETING_SCHEDULED:
        raise HTTPException(409, "A meeting is already scheduled for this pitch.")
    if m.status == MatchStatus.DECLINED:
        raise HTTPException(409, "You already declined this pitch.")
    if body.decision == "accept" and m.status == MatchStatus.ACCEPTED:
        raise HTTPException(409, "You already accepted this pitch.")
    # Responding (even after the window) cancels the pending timeout: the scheduler only acts on forwarded/viewed.
    m.status = MatchStatus.ACCEPTED if body.decision == "accept" else MatchStatus.DECLINED
    m.responded_at = utcnow()
    if body.decision == "decline":
        m.decline_reason = body.note
    db.add(InvestorDecision(match_id=m.id, investor_id=user.id, decision=body.decision, note=body.note, ai_feedback_rating=body.ai_feedback_rating))
    pitch = m.pitch
    prof = user.investor_profile
    subject, html = tpl.founder_investor_response(
        founder_name=pitch.founder.full_name, startup_name=pitch.startup.name, investor_name=user.full_name,
        firm=prof.firm_name if prof else None, decision=body.decision, note=body.note, pitch_id=pitch.id,
    )
    send_email(db, OutgoingEmail(to=pitch.founder.email, subject=subject, html=html, template=f"founder_investor_{body.decision}",
                                 pitch_id=pitch.id, match_id=m.id, dedupe_key=f"decision:{m.id}:{body.decision}"))
    audit(db, f"match.{body.decision}", actor_id=user.id, entity_type="match", entity_id=m.id, ip=ip_of(request))
    db.commit()
    return _deal_card(m)


@router.post("/pitches/{pitch_id}/meeting", status_code=201)
def schedule_meeting(pitch_id: int, body: MeetingIn, request: Request, user: User = Depends(investor_only), db: Session = Depends(get_db)):
    m = _own_match(pitch_id, db, user)
    if m.status == MatchStatus.DECLINED:
        raise HTTPException(409, "You declined this pitch.")
    if any(x.status == "scheduled" for x in m.meetings):
        raise HTTPException(409, "A meeting is already scheduled. Cancel it first to reschedule.")
    try:
        tz = ZoneInfo(body.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(422, "Unknown timezone")
    start = body.start if body.start.tzinfo else body.start.replace(tzinfo=tz)
    start = start.astimezone(timezone.utc)
    now = utcnow()
    if start < now + timedelta(minutes=15):
        raise HTTPException(422, "Meeting must be at least 15 minutes in the future.")
    if start > now + timedelta(days=90):
        raise HTTPException(422, "Meeting must be within the next 90 days.")

    pitch = m.pitch
    founder = pitch.founder
    title = f"{pitch.startup.name} × {user.full_name} — intro meeting"
    link = create_meeting_link(title, start, body.duration_minutes, [user.email, founder.email], body.notes or "")
    meeting = Meeting(match_id=m.id, pitch_id=pitch.id, investor_id=user.id, founder_id=founder.id, scheduled_start=start,
                      duration_minutes=body.duration_minutes, timezone=body.timezone, meeting_url=link.url, provider=link.provider,
                      external_event_id=link.external_event_id, notes=body.notes)
    db.add(meeting)
    m.status = MatchStatus.MEETING_SCHEDULED
    m.responded_at = m.responded_at or now
    db.add(InvestorDecision(match_id=m.id, investor_id=user.id, decision="schedule", note=body.notes))
    db.flush()

    ics = build_ics(uid=f"meeting-{meeting.id}-{uuid.uuid4().hex[:8]}@pitchscreen", title=title, start=start, minutes=body.duration_minutes,
                    url=link.url, description=f"Investor meeting about {pitch.startup.name}", organizer=settings.SENDER_EMAIL,
                    attendees=[user.email, founder.email])
    attach = [Attachment("invite.ics", ics.encode(), "text/calendar")]
    prof = user.investor_profile
    investor_label = user.full_name + (f" ({prof.firm_name})" if prof and prof.firm_name else "")
    for to, name, other, role in ((founder.email, founder.full_name, investor_label, "founder"),
                                  (user.email, user.full_name, f"{founder.full_name} (founder)", "investor")):
        subject, html = tpl.meeting_scheduled(recipient_name=name, other_party=other, startup_name=pitch.startup.name, start=start,
                                              tz=body.timezone, minutes=body.duration_minutes, url=link.url, notes=body.notes, role=role)
        send_email(db, OutgoingEmail(to=to, subject=subject, html=html, template=f"meeting_scheduled_{role}", attachments=attach,
                                     pitch_id=pitch.id, match_id=m.id, dedupe_key=f"meeting:{meeting.id}:{role}"))
    audit(db, "meeting.scheduled", actor_id=user.id, entity_type="meeting", entity_id=meeting.id, ip=ip_of(request),
          details={"start": start.isoformat(), "provider": link.provider})
    db.commit()
    return meeting_out(meeting)
