from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import founder_only, get_owned_pitch
from app.api.serializers import question_out
from app.core.ratelimit import limiter
from app.db.base import utcnow
from app.db.session import get_db
from app.models import InterviewQuestion, PitchStatus, User
from app.services import interview as interview_svc
from app.services.platform import audit
from app.worker.queue import enqueue

router = APIRouter(prefix="/api/pitches/{pitch_id}/interview", tags=["interview"])


class AnswerIn(BaseModel):
    question_id: int
    answer: str = Field(min_length=1, max_length=5000)


class SkipIn(BaseModel):
    question_id: int


def _state(pitch) -> dict:
    nxt = interview_svc.next_question(pitch)
    answered = sum(1 for q in pitch.questions if q.status == "answered")
    return {
        "status": pitch.status,
        "questions": [question_out(q) for q in pitch.questions],
        "next_question": question_out(nxt) if nxt else None,
        "answered": answered,
        "total": len(pitch.questions),
        "can_complete": pitch.status == PitchStatus.INTERVIEW and nxt is None,
    }


def _interview_pitch(pitch_id: int, db: Session, user: User, *, require_open: bool = True):
    pitch = get_owned_pitch(pitch_id, db, user)
    if require_open and pitch.status != PitchStatus.INTERVIEW:
        raise HTTPException(409, "The interview for this pitch is not open.")
    return pitch


def _question(pitch, question_id: int) -> InterviewQuestion:
    q = next((q for q in pitch.questions if q.id == question_id), None)
    if q is None:
        raise HTTPException(404, "Question not found")
    if q.status != "pending":
        raise HTTPException(409, "This question has already been answered.")
    return q


@router.get("")
def get_interview(pitch_id: int, user: User = Depends(founder_only), db: Session = Depends(get_db)):
    return _state(_interview_pitch(pitch_id, db, user, require_open=False))


@router.post("/answer")
def answer(pitch_id: int, body: AnswerIn, user: User = Depends(founder_only), db: Session = Depends(get_db)):
    limiter.check(f"answer:{user.id}", 60, 3600)
    pitch = _interview_pitch(pitch_id, db, user)
    q = _question(pitch, body.question_id)
    if len(body.answer.strip()) < 2:
        raise HTTPException(422, "Please write an answer.")
    result = interview_svc.record_answer(db, pitch, q, body.answer)
    db.commit()
    db.refresh(pitch)
    a = result["answer"]
    return {
        **_state(pitch),
        "feedback": {
            "assessment": a.assessment,
            "notes": a.assessment_notes,
            "contradiction": a.contradiction,
            "follow_up_added": result["follow_up"] is not None,
            "ai_unavailable": result["ai_error"] is not None,
        },
    }


@router.post("/skip")
def skip(pitch_id: int, body: SkipIn, user: User = Depends(founder_only), db: Session = Depends(get_db)):
    pitch = _interview_pitch(pitch_id, db, user)
    q = _question(pitch, body.question_id)
    q.status = "skipped"
    db.commit()
    db.refresh(pitch)
    return _state(pitch)


@router.post("/complete")
def complete(pitch_id: int, user: User = Depends(founder_only), db: Session = Depends(get_db)):
    pitch = _interview_pitch(pitch_id, db, user)
    if interview_svc.next_question(pitch) is not None:
        raise HTTPException(409, "Please answer or skip the remaining questions first.")
    pitch.status = PitchStatus.EVALUATING
    pitch.status_detail = "Queued for research and scoring"
    pitch.interview_completed_at = utcnow()
    enqueue(db, "evaluate_submission", {"pitch_id": pitch.id, "stage": "evaluate"}, max_attempts=5)
    audit(db, "pitch.interview_completed", actor_id=user.id, entity_type="pitch", entity_id=pitch.id)
    db.commit()
    return _state(pitch)
