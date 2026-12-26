from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import admin_only
from app.db.session import get_db
from app.models import EmailLog, Job, PitchSubmission, User
from app.services.pipeline import check_response_timeouts
from app.services.platform import all_settings, audit, set_setting

router = APIRouter(prefix="/api/admin", tags=["admin"])


class SettingsIn(BaseModel):
    qualification_threshold: Optional[float] = Field(default=None, ge=0, le=10)
    investor_response_hours: Optional[float] = Field(default=None, gt=0, le=24 * 14)
    match_top_n: Optional[int] = Field(default=None, ge=1, le=20)


@router.get("/settings")
def get_settings_(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    return all_settings(db)


@router.put("/settings")
def put_settings(body: SettingsIn, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    changes = {k: (round(v, 2) if k == "qualification_threshold" else v) for k, v in body.model_dump().items() if v is not None}
    if not changes:
        raise HTTPException(422, "Nothing to update")
    for k, v in changes.items():
        set_setting(db, k, v)
    audit(db, "settings.updated", actor_id=user.id, details=changes)
    db.commit()
    return all_settings(db)


@router.get("/stats")
def stats(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    by_status = dict(db.query(PitchSubmission.status, func.count()).group_by(PitchSubmission.status).all())
    users = dict(db.query(User.role, func.count()).group_by(User.role).all())
    jobs = dict(db.query(Job.status, func.count()).group_by(Job.status).all())
    emails = dict(db.query(EmailLog.status, func.count()).group_by(EmailLog.status).all())
    return {"pitches_by_status": by_status, "users_by_role": users, "jobs_by_status": jobs, "emails_by_status": emails}


@router.post("/run-timeouts")
def run_timeouts(user: User = Depends(admin_only)):
    """Trigger the 24h response-timeout sweep immediately (it also runs automatically)."""
    return {"marked_no_response": check_response_timeouts()}
