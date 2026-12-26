"""Email delivery with provider fallback, logging and idempotency.

Providers: resend (RESEND_API_KEY), smtp (SMTP_HOST...), console (logs only — for local dev).
EMAIL_PROVIDER=auto picks resend → smtp → console.
Every email is written to email_logs. A `dedupe_key` guarantees an email is sent at most once
(e.g. the 24h no-response notice), even if a job is retried or two workers race.
"""
from __future__ import annotations

import base64
import logging
import smtplib
from dataclasses import dataclass, field
from email.message import EmailMessage

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import EmailLog

log = logging.getLogger(__name__)


@dataclass
class Attachment:
    filename: str
    content: bytes
    content_type: str = "application/octet-stream"


@dataclass
class OutgoingEmail:
    to: str
    subject: str
    html: str
    template: str
    attachments: list[Attachment] = field(default_factory=list)
    dedupe_key: str | None = None
    pitch_id: int | None = None
    match_id: int | None = None


def provider_name() -> str:
    p = settings.EMAIL_PROVIDER.lower()
    if p != "auto":
        return p
    if settings.RESEND_API_KEY:
        return "resend"
    if settings.SMTP_HOST:
        return "smtp"
    return "console"


def _send_resend(msg: OutgoingEmail) -> str | None:
    import resend

    resend.api_key = settings.RESEND_API_KEY
    payload = {"from": settings.SENDER_EMAIL, "to": [msg.to], "subject": msg.subject, "html": msg.html}
    if msg.attachments:
        payload["attachments"] = [{"filename": a.filename, "content": base64.b64encode(a.content).decode()} for a in msg.attachments]
    res = resend.Emails.send(payload)
    return (res or {}).get("id")


def _send_smtp(msg: OutgoingEmail) -> str | None:
    em = EmailMessage()
    em["From"] = settings.SENDER_EMAIL
    em["To"] = msg.to
    em["Subject"] = msg.subject
    em.set_content("This email requires an HTML-capable client.")
    em.add_alternative(msg.html, subtype="html")
    for a in msg.attachments:
        maintype, subtype = a.content_type.split("/", 1)
        em.add_attachment(a.content, maintype=maintype, subtype=subtype, filename=a.filename)
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=30) as s:
        if settings.SMTP_USE_TLS:
            s.starttls()
        if settings.SMTP_USER:
            s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        s.send_message(em)
    return None


def send_email(db: Session, msg: OutgoingEmail) -> EmailLog | None:
    """Send and log. Returns None if this dedupe_key was already sent."""
    provider = provider_name()
    entry = EmailLog(
        to_email=msg.to, subject=msg.subject[:500], template=msg.template, status="pending", provider=provider,
        dedupe_key=msg.dedupe_key, pitch_id=msg.pitch_id, match_id=msg.match_id,
    )
    if msg.dedupe_key:
        try:
            with db.begin_nested():
                db.add(entry)
                db.flush()
        except IntegrityError:
            log.info("email with dedupe_key=%s already sent; skipping", msg.dedupe_key)
            return None
    else:
        db.add(entry)
        db.flush()

    try:
        if provider == "resend":
            entry.provider_message_id = _send_resend(msg)
            entry.status = "sent"
        elif provider == "smtp":
            entry.provider_message_id = _send_smtp(msg)
            entry.status = "sent"
        else:
            log.info("[console email] to=%s subject=%s template=%s", msg.to, msg.subject, msg.template)
            entry.status = "logged"
    except Exception as exc:  # noqa: BLE001 - never let email failures break the workflow
        entry.status = "failed"
        entry.error = str(exc)[:1000]
        log.error("email to %s failed via %s: %s", msg.to, provider, exc)
    db.flush()
    return entry
