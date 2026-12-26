"""HTML email templates. All user-supplied values are HTML-escaped."""
from __future__ import annotations

from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from app.core.config import settings

BRAND = "#4F46E5"


def _e(v) -> str:
    return escape(str(v if v is not None else ""))


def _list(items) -> str:
    items = [i for i in (items or []) if i]
    if not items:
        return "<p style='color:#6b7280;margin:0'>—</p>"
    return "<ul style='margin:0;padding-left:18px;color:#374151'>" + "".join(f"<li style='margin:4px 0'>{_e(i)}</li>" for i in items) + "</ul>"


def _button(url: str, label: str) -> str:
    return (
        f"<a href='{_e(url)}' style='display:inline-block;background:{BRAND};color:#fff;padding:12px 22px;"
        f"border-radius:8px;text-decoration:none;font-weight:600;font-size:14px'>{_e(label)}</a>"
    )


def layout(title: str, body: str) -> str:
    return f"""<!doctype html><html><body style="margin:0;background:#f4f4f7;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif">
<div style="max-width:620px;margin:0 auto;padding:28px 16px">
  <div style="font-weight:700;font-size:15px;color:#111827;margin-bottom:16px">
    <span style="display:inline-block;width:22px;height:22px;background:{BRAND};border-radius:6px;color:#fff;text-align:center;line-height:22px;font-size:12px;margin-right:6px">P</span>{_e(settings.APP_NAME)}
  </div>
  <div style="background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:28px">
    <h1 style="font-size:20px;color:#111827;margin:0 0 16px">{_e(title)}</h1>
    {body}
  </div>
  <p style="color:#9ca3af;font-size:12px;text-align:center;margin-top:18px">{_e(settings.APP_NAME)} · AI pitch screening platform. AI recommendations support, but never replace, human investment decisions.</p>
</div></body></html>"""


def _section(label: str, content_html: str) -> str:
    return f"<div style='margin:18px 0'><div style='font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;color:#6b7280;margin-bottom:6px'>{_e(label)}</div>{content_html}</div>"


def _p(text) -> str:
    return f"<p style='margin:0;color:#374151;line-height:1.55'>{_e(text)}</p>"


def fmt_dt(dt: datetime, tz: str = "UTC") -> str:
    try:
        local = dt.astimezone(ZoneInfo(tz))
    except Exception:  # noqa: BLE001
        local, tz = dt, "UTC"
    return local.strftime("%A, %d %B %Y at %H:%M ") + tz


# ----------------------------------------------------------------- templates
def investor_new_pitch(*, investor_name, startup_name, founder_name, industry, stage, score, summary: dict, one_liner, deadline, pitch_id):
    s = summary or {}
    url = f"{settings.FRONTEND_URL}/investor/pitches/{pitch_id}"
    body = f"""
<p style="color:#374151;margin:0 0 14px">Hello {_e(investor_name)},</p>
<p style="color:#374151;margin:0 0 18px;line-height:1.55">A new startup pitch has successfully passed our AI screening process and matches your investment profile.</p>
<table style="width:100%;border-collapse:collapse;font-size:14px;margin-bottom:8px">
  <tr><td style="padding:6px 0;color:#6b7280;width:150px">Startup</td><td style="padding:6px 0;color:#111827;font-weight:600">{_e(startup_name)}</td></tr>
  <tr><td style="padding:6px 0;color:#6b7280">Founder</td><td style="padding:6px 0;color:#111827">{_e(founder_name)}</td></tr>
  <tr><td style="padding:6px 0;color:#6b7280">Industry / stage</td><td style="padding:6px 0;color:#111827">{_e(industry)} · {_e(stage)}</td></tr>
  <tr><td style="padding:6px 0;color:#6b7280">AI evaluation score</td><td style="padding:6px 0;color:{BRAND};font-weight:700;font-size:16px">{_e(score)}/10</td></tr>
</table>
{_section("Business overview", _p(s.get("business_overview") or one_liner))}
{_section("Problem", _p(s.get("problem")))}
{_section("Solution", _p(s.get("solution")))}
{_section("Market opportunity", _p(s.get("market_opportunity")))}
{_section("Business model", _p(s.get("business_model")))}
{_section("Funding requirements", _p(s.get("funding_requirements")))}
{_section("Key strengths", _list(s.get("key_strengths")))}
{_section("Potential risks", _list(s.get("potential_risks")))}
<div style="background:#f9fafb;border:1px solid #e5e7eb;border-radius:8px;padding:12px 14px;margin:20px 0;color:#374151;font-size:14px">
  Please respond by <strong>{_e(fmt_dt(deadline))}</strong>. If there is no response by then, the founder will be told no meeting has been scheduled (this is not shown as a rejection).
</div>
<p style="margin:0 0 18px;color:#374151;font-size:14px">You can review the complete pitch, evaluation report, verification sources and founder responses in your investor dashboard. If you are interested, you can schedule a meeting with the founder there.</p>
{_button(url, "Review pitch & respond")}
"""
    return f"New Qualified Startup Pitch – {startup_name}", layout("New qualified startup pitch", body)


def founder_evaluation(*, founder_name, startup_name, score, threshold, qualified: bool, summary, recommendations, pitch_id):
    url = f"{settings.FRONTEND_URL}/founder/pitches/{pitch_id}"
    if qualified:
        title = "Your pitch qualified for investor review"
        intro = f"Great news — {startup_name} scored {score}/10 (threshold {threshold}) and has been marked <strong>Qualified</strong>. We are matching it with relevant investors and will keep you updated."
    else:
        title = "Your pitch evaluation is ready"
        intro = f"{startup_name} scored {score}/10 (threshold {threshold}) and has been marked <strong>Needs Improvement</strong>. This is not a rejection: your report explains exactly what to strengthen, and you can update and resubmit at any time."
    body = f"""
<p style="color:#374151;margin:0 0 14px">Hi {_e(founder_name)},</p>
<p style="color:#374151;margin:0 0 6px;line-height:1.55">{intro}</p>
{_section("Assessment", _p(summary))}
{_section("Top recommendations", _list((recommendations or [])[:4]))}
<div style="margin-top:22px">{_button(url, "View full evaluation report")}</div>
"""
    return (f"Pitch qualified – {startup_name}" if qualified else f"Your pitch evaluation – {startup_name}"), layout(title, body)


def founder_forwarded(*, founder_name, startup_name, investor_count, hours, pitch_id):
    url = f"{settings.FRONTEND_URL}/founder/pitches/{pitch_id}"
    body = f"""
<p style="color:#374151;margin:0 0 14px">Hi {_e(founder_name)},</p>
<p style="color:#374151;line-height:1.55;margin:0 0 18px">{_e(startup_name)} has been forwarded to <strong>{investor_count}</strong> matched investor{'s' if investor_count != 1 else ''}. Each investor has a {hours:g}-hour response window. We'll email you as soon as anyone responds.</p>
{_button(url, "Track status")}
"""
    return f"Your pitch was sent to {investor_count} investor{'s' if investor_count != 1 else ''}", layout("Your pitch is with investors", body)


def founder_no_match(*, founder_name, startup_name, pitch_id):
    url = f"{settings.FRONTEND_URL}/founder/pitches/{pitch_id}"
    body = f"""
<p style="color:#374151;margin:0 0 14px">Hi {_e(founder_name)},</p>
<p style="color:#374151;line-height:1.55;margin:0 0 18px">{_e(startup_name)} qualified, but there is currently no investor on the platform whose profile matches your sector and stage. Your pitch stays qualified and will be matched as new investors join — you can also request matching again from your dashboard.</p>
{_button(url, "View your pitch")}
"""
    return f"Qualified – awaiting a matching investor ({startup_name})", layout("Awaiting a matching investor", body)


def founder_investor_response(*, founder_name, startup_name, investor_name, firm, decision, note, pitch_id):
    url = f"{settings.FRONTEND_URL}/founder/pitches/{pitch_id}"
    who = f"{investor_name}" + (f" ({firm})" if firm else "")
    if decision == "accept":
        title = "An investor is interested"
        text = f"{who} reviewed {startup_name} and is interested in meeting. They will propose a meeting time through the platform shortly."
    else:
        title = "Update from an investor"
        text = f"{who} reviewed {startup_name} and decided not to move forward at this time. This decision applies to this investor only — your pitch remains qualified and you can request matching with other investors."
    body = f"""
<p style="color:#374151;margin:0 0 14px">Hi {_e(founder_name)},</p>
<p style="color:#374151;line-height:1.55;margin:0 0 6px">{_e(text)}</p>
{_section("Note from the investor", _p(note)) if note else ""}
<div style="margin-top:20px">{_button(url, "Open dashboard")}</div>
"""
    return (f"{investor_name} is interested in {startup_name}" if decision == "accept" else f"Investor update – {startup_name}"), layout(title, body)


def meeting_scheduled(*, recipient_name, other_party, startup_name, start, tz, minutes, url, notes, role):
    dash = f"{settings.FRONTEND_URL}/{role}/meetings"
    body = f"""
<p style="color:#374151;margin:0 0 14px">Hi {_e(recipient_name)},</p>
<p style="color:#374151;line-height:1.55;margin:0 0 18px">A meeting about <strong>{_e(startup_name)}</strong> has been scheduled.</p>
<table style="width:100%;border-collapse:collapse;font-size:14px">
  <tr><td style="padding:6px 0;color:#6b7280;width:150px">With</td><td style="padding:6px 0;color:#111827;font-weight:600">{_e(other_party)}</td></tr>
  <tr><td style="padding:6px 0;color:#6b7280">Date &amp; time</td><td style="padding:6px 0;color:#111827">{_e(fmt_dt(start, tz))}</td></tr>
  <tr><td style="padding:6px 0;color:#6b7280">Duration</td><td style="padding:6px 0;color:#111827">{minutes} minutes</td></tr>
  <tr><td style="padding:6px 0;color:#6b7280">Status</td><td style="padding:6px 0;color:#059669;font-weight:600">Scheduled</td></tr>
  <tr><td style="padding:6px 0;color:#6b7280">Meeting link</td><td style="padding:6px 0"><a href="{_e(url)}" style="color:{BRAND}">{_e(url)}</a></td></tr>
</table>
{_section("Notes", _p(notes)) if notes else ""}
<p style="color:#6b7280;font-size:13px;margin:16px 0">A calendar invite (.ics) is attached.</p>
<div>{_button(url, "Join meeting")} &nbsp; <a href="{_e(dash)}" style="color:{BRAND};font-size:14px">View in dashboard</a></div>
"""
    return f"Meeting scheduled – {startup_name}", layout("Meeting scheduled", body)


def founder_no_response(*, founder_name, startup_name, investor_label, hours, pitch_id):
    url = f"{settings.FRONTEND_URL}/founder/pitches/{pitch_id}"
    body = f"""
<p style="color:#374151;margin:0 0 14px">Hi {_e(founder_name)},</p>
<p style="color:#374151;line-height:1.55;margin:0 0 12px">{_e(investor_label)} did not respond to your pitch for <strong>{_e(startup_name)}</strong> within the {hours:g}-hour response window, so <strong>no meeting has been scheduled</strong>.</p>
<p style="color:#374151;line-height:1.55;margin:0 0 18px">This is <strong>not a rejection</strong> — the investor simply did not reply in time. Your pitch remains qualified and you are free to submit it to other investors from your dashboard.</p>
{_button(url, "Submit to other investors")}
"""
    return f"No response yet from investor – {startup_name}", layout("No investor response within the window", body)
