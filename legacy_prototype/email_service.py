import resend
from dotenv import load_dotenv
import os

load_dotenv()

resend.api_key = os.getenv("RESEND_API_KEY")
SENDER_EMAIL = os.getenv("SENDER_EMAIL", "onboarding@resend.dev")
BASE_URL = os.getenv("BASE_URL", "http://localhost:3001")


def send_email(to_email, subject, html_content):
    """Base function — sab emails isi se jaate hain."""
    try:
        response = resend.Emails.send({
            "from": SENDER_EMAIL,
            "to": to_email,
            "subject": subject,
            "html": html_content
        })
        print(f"Email sent! ID: {response['id']}")
        return True
    except Exception as e:
        print(f"Email failed: {e}")
        return False


def send_pitch_to_investor(
    investor_email,
    investor_name,
    founder_name,
    pitch_text,
    scores,
    research_results,
    competitors,
    pitch_id,
    deadline
):
    """Investor ko pitch summary + accept/decline buttons."""

    claims_html = ""
    for r in research_results:
        icon = "✅" if r["status"] == "VERIFIED" else "❌"
        claims_html += f"<li>{icon} {r['claim']} — {r['explanation']}</li>"

    competitors_html = ""
    for c in competitors:
        competitors_html += f"<li>⚔️ {c}</li>"

    deadline_str = deadline.strftime("%A, %B %d at %I:%M %p IST")

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <div style="background: #2E5C8A; padding: 24px; border-radius: 12px 12px 0 0;">
            <h1 style="color: white; margin: 0;">🚀 New Pitch Received</h1>
            <p style="color: #cce0f5; margin: 8px 0 0 0;">AI Pitch Screening Agent</p>
        </div>
        <div style="background: white; padding: 24px; border: 1px solid #eee;">
            <p>Hi {investor_name},</p>
            <p>A new pitch has been evaluated and scored well enough for your review.</p>
            <div style="background: #f8f9fa; border-radius: 8px; padding: 16px; margin: 16px 0;">
                <h3 style="margin: 0 0 8px 0;">👤 Founder: {founder_name}</h3>
                <p style="margin: 0; color: #555;">{pitch_text[:300]}...</p>
            </div>
            <h3>📊 AI Scores</h3>
            <table style="width: 100%; border-collapse: collapse;">
                <tr style="background: #f0f4f8;">
                    <td style="padding: 8px;">Market</td>
                    <td style="padding: 8px;"><strong>{scores['market_score']}/10</strong></td>
                </tr>
                <tr>
                    <td style="padding: 8px;">Team</td>
                    <td style="padding: 8px;"><strong>{scores['team_score']}/10</strong></td>
                </tr>
                <tr style="background: #f0f4f8;">
                    <td style="padding: 8px;">Traction</td>
                    <td style="padding: 8px;"><strong>{scores['traction_score']}/10</strong></td>
                </tr>
                <tr>
                    <td style="padding: 8px;">Uniqueness</td>
                    <td style="padding: 8px;"><strong>{scores['uniqueness_score']}/10</strong></td>
                </tr>
                <tr style="background: #2E5C8A; color: white;">
                    <td style="padding: 8px;"><strong>Final Score</strong></td>
                    <td style="padding: 8px;"><strong>{scores['final_score']}/10</strong></td>
                </tr>
            </table>
            <h3>✅ Verified Claims</h3>
            <ul>{claims_html}</ul>
            <h3>⚔️ Competitors</h3>
            <ul>{competitors_html}</ul>
            <div style="background: #fff3cd; border-radius: 8px; padding: 16px; margin: 24px 0;">
                <p style="margin: 0;">⚠️ Please respond by <strong>{deadline_str}</strong></p>
            </div>
            <div style="text-align: center; margin: 32px 0;">
                <a href="{BASE_URL}/investor/confirm/{pitch_id}"
                   style="background: #28a745; color: white; padding: 14px 32px;
                          border-radius: 8px; text-decoration: none;
                          font-weight: bold; margin-right: 16px;">
                    ✅ Schedule Meeting
                </a>
                <a href="{BASE_URL}/investor/decline/{pitch_id}"
                   style="background: #dc3545; color: white; padding: 14px 32px;
                          border-radius: 8px; text-decoration: none; font-weight: bold;">
                    ❌ Decline
                </a>
            </div>
        </div>
        <div style="background: #f8f9fa; padding: 16px; border-radius: 0 0 12px 12px; text-align: center;">
            <p style="color: #888; font-size: 12px; margin: 0;">
                AI Pitch Screening Agent — Automated evaluation system
            </p>
        </div>
    </div>
    """

    return send_email(
        investor_email,
        f"New Pitch: {founder_name} — Score {scores['final_score']}/10",
        html
    )


def send_decision_to_founder(
    founder_email,
    founder_name,
    decision,
    scores,
    feedback,
    meeting_time=None,
    meet_link=None
):
    """Founder ko decision email."""

    if decision == "ACCEPT":
        header_color = "#28a745"
        header_text = "🎉 Congratulations! Your pitch has been shortlisted!"
        body_html = f"""
            <p>Hi {founder_name},</p>
            <p>Great news! Your pitch has been reviewed and forwarded to an investor.</p>
            <div style="background: #e6f4ea; border-radius: 8px; padding: 16px; margin: 16px 0;">
                <h3 style="color: #28a745; margin: 0 0 8px 0;">
                    Your Score: {scores['final_score']}/10
                </h3>
                <p style="margin: 0;">The investor will respond within 48 hours.</p>
            </div>
            <h3>📊 Score Breakdown</h3>
            <ul>
                <li>Market: {scores['market_score']}/10</li>
                <li>Team: {scores['team_score']}/10</li>
                <li>Traction: {scores['traction_score']}/10</li>
                <li>Uniqueness: {scores['uniqueness_score']}/10</li>
            </ul>
            <p>We'll email you as soon as the investor responds!</p>
        """
    else:
        header_color = "#dc3545"
        header_text = "Your pitch needs more work"
        feedback_html = "".join([f"<li>💡 {f}</li>" for f in feedback])
        body_html = f"""
            <p>Hi {founder_name},</p>
            <p>Thank you for submitting your pitch. After evaluation,
            it didn't meet our threshold at this stage.</p>
            <div style="background: #fde8e8; border-radius: 8px; padding: 16px; margin: 16px 0;">
                <h3 style="color: #dc3545; margin: 0 0 8px 0;">
                    Score: {scores['final_score']}/10
                </h3>
                <p style="margin: 0;">Minimum required: 6.5/10</p>
            </div>
            <h3>💡 What to Improve</h3>
            <ul>{feedback_html}</ul>
            <div style="text-align: center; margin: 24px 0;">
                <a href="{BASE_URL}"
                   style="background: #2E5C8A; color: white; padding: 14px 32px;
                          border-radius: 8px; text-decoration: none; font-weight: bold;">
                    🔄 Resubmit Improved Pitch
                </a>
            </div>
        """

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <div style="background: {header_color}; padding: 24px; border-radius: 12px 12px 0 0;">
            <h1 style="color: white; margin: 0;">{header_text}</h1>
        </div>
        <div style="background: white; padding: 24px; border: 1px solid #eee;">
            {body_html}
        </div>
        <div style="background: #f8f9fa; padding: 16px; border-radius: 0 0 12px 12px; text-align: center;">
            <p style="color: #888; font-size: 12px; margin: 0;">
                AI Pitch Screening Agent — Automated evaluation system
            </p>
        </div>
    </div>
    """

    subject = "🎉 Your pitch has been shortlisted!" if decision == "ACCEPT" else "Pitch evaluation results"
    return send_email(founder_email, subject, html)


def send_reminder_to_investor(investor_email, investor_name, founder_name, pitch_id, deadline):
    """24 hour reminder investor ko."""

    deadline_str = deadline.strftime("%A, %B %d at %I:%M %p IST")

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 24px;">
        <h2>⏰ Reminder: Pitch response needed</h2>
        <p>Hi {investor_name},</p>
        <p>This is a reminder that <strong>{founder_name}'s</strong> pitch
        is waiting for your response.</p>
        <p>⚠️ Deadline: <strong>{deadline_str}</strong></p>
        <div style="text-align: center; margin: 24px 0;">
            <a href="{BASE_URL}/investor/confirm/{pitch_id}"
               style="background: #28a745; color: white; padding: 14px 32px;
                      border-radius: 8px; text-decoration: none;
                      font-weight: bold; margin-right: 16px;">
                ✅ Schedule Meeting
            </a>
            <a href="{BASE_URL}/investor/decline/{pitch_id}"
               style="background: #dc3545; color: white; padding: 14px 32px;
                      border-radius: 8px; text-decoration: none; font-weight: bold;">
                ❌ Decline
            </a>
        </div>
    </div>
    """

    return send_email(
        investor_email,
        f"⏰ Reminder: {founder_name}'s pitch needs your response",
        html
    )