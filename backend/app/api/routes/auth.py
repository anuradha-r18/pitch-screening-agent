from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, ip_of
from app.api.serializers import user_out
from app.core.config import settings
from app.core.ratelimit import rate_limit
from app.core.security import create_access_token, hash_password, verify_password
from app.db.base import utcnow
from app.db.session import get_db
from app.models import FounderProfile, InvestorProfile, Role, User
from app.services.platform import audit

router = APIRouter(prefix="/api/auth", tags=["auth"])


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    role: Literal["founder", "investor", "admin"] = "founder"
    phone: Optional[str] = Field(default=None, max_length=40)
    firm_name: Optional[str] = Field(default=None, max_length=200)


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)


class MeUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=40)


def _token_response(user: User) -> dict:
    return {"access_token": create_access_token(user.id, user.role), "token_type": "bearer", "user": user_out(user)}


@router.post("/signup", dependencies=[Depends(rate_limit("signup", 10, 3600))])
def signup(body: SignupIn, request: Request, db: Session = Depends(get_db)):
    if body.role == Role.ADMIN and not settings.ALLOW_ADMIN_SIGNUP:
        raise HTTPException(403, "Admin accounts cannot be created through signup")
    email = body.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=email, password_hash=hash_password(body.password), role=body.role, full_name=body.full_name.strip(), phone=body.phone)
    db.add(user)
    db.flush()
    if body.role == Role.FOUNDER:
        db.add(FounderProfile(user_id=user.id))
    elif body.role == Role.INVESTOR:
        db.add(InvestorProfile(user_id=user.id, firm_name=body.firm_name, sectors=[], stages=[], geographies=[]))
    audit(db, "user.signup", actor_id=user.id, entity_type="user", entity_id=user.id, details={"role": body.role}, ip=ip_of(request))
    db.commit()
    db.refresh(user)
    return _token_response(user)


@router.post("/login", dependencies=[Depends(rate_limit("login", 20, 300))])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(403, "This account is disabled")
    user.last_login_at = utcnow()
    audit(db, "user.login", actor_id=user.id, entity_type="user", entity_id=user.id, ip=ip_of(request))
    db.commit()
    return _token_response(user)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.patch("/me")
def update_me(body: MeUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user = db.merge(user)
    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.phone is not None:
        user.phone = body.phone
    db.commit()
    return user_out(user)
