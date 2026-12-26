from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.serializers import meeting_out
from app.db.session import get_db
from app.models import Meeting, MatchStatus, Role, User
from app.services.platform import audit

router = APIRouter(prefix="/api/meetings", tags=["meetings"])


@router.get("")
def list_meetings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Meeting)
    if user.role == Role.FOUNDER:
        q = q.filter(Meeting.founder_id == user.id)
    elif user.role == Role.INVESTOR:
        q = q.filter(Meeting.investor_id == user.id)
    return [meeting_out(m) for m in q.order_by(Meeting.scheduled_start.desc()).limit(300)]


@router.post("/{meeting_id}/cancel")
def cancel_meeting(meeting_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = db.get(Meeting, meeting_id)
    if m is None or (user.role != Role.ADMIN and user.id not in (m.investor_id, m.founder_id)):
        raise HTTPException(404, "Meeting not found")
    if m.status != "scheduled":
        raise HTTPException(409, "Meeting is not scheduled")
    m.status = "cancelled"
    if m.match.status == MatchStatus.MEETING_SCHEDULED:
        m.match.status = MatchStatus.ACCEPTED
    audit(db, "meeting.cancelled", actor_id=user.id, entity_type="meeting", entity_id=m.id)
    db.commit()
    return meeting_out(m)
