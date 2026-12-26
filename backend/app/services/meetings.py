"""Meeting link generation + calendar invites.

Providers:
* jitsi  (default, no credentials): creates a unique, unguessable Jitsi Meet room URL.
* google (optional): creates a Google Calendar event with a Google Meet link using a service
  account with domain-wide delegation (GOOGLE_SERVICE_ACCOUNT_FILE + GOOGLE_CALENDAR_IMPERSONATE).
Every meeting email also carries an .ics invite so it lands in any calendar.
"""
from __future__ import annotations

import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.core.config import settings

log = logging.getLogger(__name__)


@dataclass
class MeetingLink:
    url: str
    provider: str
    external_event_id: str | None = None


def _jitsi(title: str) -> MeetingLink:
    slug = "".join(c for c in title.title() if c.isalnum())[:30] or "Pitch"
    return MeetingLink(url=f"https://meet.jit.si/PitchScreen-{slug}-{secrets.token_urlsafe(9).replace('-', '').replace('_', '')}", provider="jitsi")


def _google(title: str, start: datetime, minutes: int, attendees: list[str], description: str) -> MeetingLink:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(
        settings.GOOGLE_SERVICE_ACCOUNT_FILE, scopes=["https://www.googleapis.com/auth/calendar"]
    )
    if settings.GOOGLE_CALENDAR_IMPERSONATE:
        creds = creds.with_subject(settings.GOOGLE_CALENDAR_IMPERSONATE)
    service = build("calendar", "v3", credentials=creds, cache_discovery=False)
    event = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": (start + timedelta(minutes=minutes)).isoformat()},
        "attendees": [{"email": a} for a in attendees],
        "conferenceData": {"createRequest": {"requestId": uuid.uuid4().hex, "conferenceSolutionKey": {"type": "hangoutsMeet"}}},
    }
    created = service.events().insert(calendarId=settings.GOOGLE_CALENDAR_ID, body=event, conferenceDataVersion=1, sendUpdates="all").execute()
    return MeetingLink(url=created.get("hangoutLink") or created.get("htmlLink"), provider="google_meet", external_event_id=created.get("id"))


def create_meeting_link(title: str, start: datetime, minutes: int, attendees: list[str], description: str = "") -> MeetingLink:
    if settings.MEETING_PROVIDER == "google" and settings.GOOGLE_SERVICE_ACCOUNT_FILE:
        try:
            return _google(title, start, minutes, attendees, description)
        except Exception as exc:  # noqa: BLE001
            log.error("Google Calendar meeting creation failed, falling back to Jitsi: %s", exc)
    return _jitsi(title)


def build_ics(*, uid: str, title: str, start: datetime, minutes: int, url: str, description: str, organizer: str, attendees: list[str]) -> str:
    def fmt(d: datetime) -> str:
        return d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//PitchScreen//Meetings//EN", "METHOD:REQUEST", "BEGIN:VEVENT",
        f"UID:{uid}", f"DTSTAMP:{fmt(datetime.now(timezone.utc))}", f"DTSTART:{fmt(start)}",
        f"DTEND:{fmt(start + timedelta(minutes=minutes))}", f"SUMMARY:{esc(title)}",
        f"DESCRIPTION:{esc(description + chr(10) + 'Join: ' + url)}", f"LOCATION:{esc(url)}", f"URL:{url}",
        f"ORGANIZER:mailto:{organizer}",
        *[f"ATTENDEE;ROLE=REQ-PARTICIPANT;RSVP=TRUE:mailto:{a}" for a in attendees],
        "END:VEVENT", "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"
