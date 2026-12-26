"""Investor matching: sector, stage, check size and semantic fit between thesis and pitch."""
from __future__ import annotations

import logging
import math
import re
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utcnow
from app.models import InvestorPitchMatch, InvestorProfile, PitchSubmission, Role, User

log = logging.getLogger(__name__)

STAGE_ORDER = ["idea", "pre-seed", "seed", "series a", "series b", "series c+", "growth"]


def norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9+ ]", " ", (s or "").lower()).strip()


def _cos(a, b) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1
    nb = math.sqrt(sum(y * y for y in b)) or 1
    return dot / (na * nb)


def score_investor(profile: InvestorProfile, pitch: PitchSubmission) -> tuple[float, list[str]]:
    analysis = pitch.analysis or {}
    industry = norm(analysis.get("industry_normalized") or pitch.startup.industry)
    declared = norm(pitch.startup.industry)
    stage = norm(pitch.startup.stage)
    reasons: list[str] = []
    score = 0.0

    sectors = [norm(s) for s in (profile.sectors or []) if s]
    if not sectors:
        score += 20
        reasons.append("Sector-agnostic investor")
    elif any(s and (s in industry or industry in s or s in declared or declared in s) for s in sectors):
        score += 40
        reasons.append(f"Invests in {pitch.startup.industry}")
    else:
        # Investor explicitly invests in other sectors: never forward (hard filter).
        return 0.0, ["Sector outside investor focus"]

    stages = [norm(s) for s in (profile.stages or []) if s]
    if not stages:
        score += 12
    elif stage in stages:
        score += 25
        reasons.append(f"Invests at {pitch.startup.stage} stage")
    elif stage in STAGE_ORDER and any(s in STAGE_ORDER and abs(STAGE_ORDER.index(s) - STAGE_ORDER.index(stage)) == 1 for s in stages):
        score += 10
        reasons.append("Adjacent stage focus")

    ask = analysis.get("funding_ask_usd")
    if isinstance(ask, (int, float)) and ask > 0 and (profile.check_size_min or profile.check_size_max):
        lo = profile.check_size_min or 0
        hi = profile.check_size_max or float("inf")
        if lo * 0.5 <= ask <= hi * 4:  # investors typically take part of a round
            score += 15
            reasons.append("Funding ask fits check size")
    else:
        score += 7  # unknown — neutral

    if profile.thesis_embedding and pitch.embedding and pitch.embedding.embedding:
        sim = _cos(profile.thesis_embedding, pitch.embedding.embedding)
        fit = max(0.0, min(1.0, (sim - 0.55) / 0.3))
        score += 20 * fit
        if fit > 0.5:
            reasons.append("Strong thesis fit")
    return round(score, 1), reasons


def weekly_load(db: Session, investor_id: int) -> int:
    since = utcnow() - timedelta(days=7)
    return db.query(InvestorPitchMatch).filter(InvestorPitchMatch.investor_id == investor_id, InvestorPitchMatch.forwarded_at >= since).count()


def find_matches(db: Session, pitch: PitchSubmission, top_n: int, exclude_investor_ids: set[int] | None = None) -> list[tuple[User, float, list[str]]]:
    exclude = set(exclude_investor_ids or set())
    exclude |= {m.investor_id for m in pitch.investor_matches}
    rows = (
        db.query(User, InvestorProfile)
        .join(InvestorProfile, InvestorProfile.user_id == User.id)
        .filter(User.role == Role.INVESTOR, User.is_active.is_(True), InvestorProfile.accepting_pitches.is_(True))
        .all()
    )
    ranked = []
    for user, profile in rows:
        if user.id in exclude:
            continue
        if weekly_load(db, user.id) >= (profile.max_pitches_per_week or 20):
            continue
        s, reasons = score_investor(profile, pitch)
        if s >= settings.MATCH_MIN_SCORE:
            ranked.append((user, s, reasons))
    ranked.sort(key=lambda x: -x[1])
    return ranked[:top_n]


def create_match(db: Session, pitch: PitchSubmission, investor: User, score: float, reasons: list[str], response_hours: float) -> InvestorPitchMatch:
    now = utcnow()
    m = InvestorPitchMatch(
        pitch_id=pitch.id,
        investor_id=investor.id,
        match_score=score,
        match_reasons=reasons,
        forwarded_at=now,
        response_deadline=now + timedelta(hours=response_hours),
    )
    db.add(m)
    db.flush()
    return m
