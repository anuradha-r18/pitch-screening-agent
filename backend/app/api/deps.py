from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.ratelimit import client_ip
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import InvestorPitchMatch, PitchSubmission, Role, User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    payload = decode_access_token(creds.credentials)
    if not payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired or invalid. Please sign in again.")
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found or disabled")
    return user


def require_role(*roles: str):
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have access to this resource")
        return user

    return dep


founder_only = require_role(Role.FOUNDER, Role.ADMIN)
investor_only = require_role(Role.INVESTOR, Role.ADMIN)
admin_only = require_role(Role.ADMIN)


def get_owned_pitch(pitch_id: int, db: Session, user: User) -> PitchSubmission:
    pitch = db.get(PitchSubmission, pitch_id)
    if pitch is None or (user.role != Role.ADMIN and pitch.founder_id != user.id):
        raise HTTPException(404, "Pitch not found")
    return pitch


def get_investor_match(pitch_id: int, db: Session, user: User) -> InvestorPitchMatch | None:
    """Investors may only access pitches that were forwarded to them."""
    if user.role == Role.ADMIN:
        return db.query(InvestorPitchMatch).filter_by(pitch_id=pitch_id).first()
    m = db.query(InvestorPitchMatch).filter_by(pitch_id=pitch_id, investor_id=user.id).first()
    if m is None:
        raise HTTPException(404, "Pitch not found")
    return m


def ip_of(request: Request) -> str:
    return client_ip(request)
