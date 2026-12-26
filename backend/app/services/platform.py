"""Runtime settings (admin-editable) and audit logging."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AppSetting, AuditLog

DEFAULTS = {
    "qualification_threshold": lambda: settings.QUALIFICATION_THRESHOLD,
    "investor_response_hours": lambda: settings.INVESTOR_RESPONSE_HOURS,
    "match_top_n": lambda: settings.MATCH_TOP_N,
}


def get_setting(db: Session, key: str) -> Any:
    row = db.get(AppSetting, key)
    if row is not None and isinstance(row.value, dict) and "v" in row.value:
        return row.value["v"]
    return DEFAULTS[key]()


def set_setting(db: Session, key: str, value: Any) -> None:
    if key not in DEFAULTS:
        raise KeyError(key)
    row = db.get(AppSetting, key) or AppSetting(key=key, value={})
    row.value = {"v": value}
    db.add(row)


def all_settings(db: Session) -> dict:
    return {k: get_setting(db, k) for k in DEFAULTS}


def audit(db: Session, action: str, *, actor_id: int | None = None, entity_type: str | None = None,
          entity_id: int | None = None, details: dict | None = None, ip: str | None = None) -> None:
    db.add(AuditLog(actor_user_id=actor_id, action=action, entity_type=entity_type, entity_id=entity_id, details=details, ip=ip))
