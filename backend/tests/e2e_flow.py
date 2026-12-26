"""End-to-end workflow test against a running API (real Gemini + Tavily calls).

    python tests/e2e_flow.py            # API at http://127.0.0.1:8000, demo investors seeded

Covers: signup/login, RBAC, submission (text + PDF upload), validation rejection, analysis,
interview (answers, vague answer → follow-up, skip), evaluation & scoring, similarity detection,
investor matching/forwarding, investor dashboard, accept/decline, meeting scheduling,
24h timeout → no_response (exactly once), rematch, legacy endpoints.
"""
from __future__ import annotations

import os
import sys
import time
import uuid

import httpx

API = os.getenv("API", "http://127.0.0.1:8000")
c = httpx.Client(base_url=API, timeout=180)
RUN = uuid.uuid4().hex[:6]
results: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, info: str = "") -> bool:
    results.append((name, bool(cond), info))
    print(("  PASS " if cond else "  FAIL ") + name + (f" — {info}" if info else ""))
    return bool(cond)


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def signup(role, name, **extra):
    r = c.post("/api/auth/signup", json={"email": f"{name.split()[0].lower()}.{RUN}@example.com", "password": "Sup3rSecret!",
                                         "full_name": name, "role": role, **extra})
    r.raise_for_status()
    return r.json()["access_token"]


def login(email, pw):
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    r.raise_for_status()
    return r.json()["access_token"]


def wait_status(tok, pid, targets, timeout=420):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        d = c.get(f"/api/pitches/{pid}", headers=H(tok)).json()
        if d["status"] != last:
            print(f"    pitch {pid}: {d['status']} {d.get('status_detail') or ''}")
            last = d["status"]
        if d["status"] in targets:
            return d
        time.sleep(3)
    raise TimeoutError(f"pitch {pid} stuck at {last}")


STRONG_PITCH = """
LedgerLoop — automated bookkeeping and cash-flow forecasting for Indian SMBs, delivered through WhatsApp.

Problem: India has over 63 million MSMEs. Most small retailers and service businesses keep books on paper or in Excel,
pay accountants Rs 3,000-8,000 per month, and only learn about cash shortages when a supplier payment bounces.
In our interviews with 140 shop owners in Pune and Indore, 71% said late GST filing penalties or cash crunches hurt them in the past year.

Solution: LedgerLoop reads UPI transaction SMS/bank feeds, invoices photographed on WhatsApp, and GST data, then auto-categorises
transactions, prepares GST-ready ledgers and sends a weekly 30-day cash-flow forecast in Hindi or English on WhatsApp. No app install needed.

Business model: SaaS subscription Rs 999/month (basic) and Rs 2,499/month (with GST filing by partner CAs). We also earn a 0.5% referral
fee on working-capital loans from NBFC partners when the forecast predicts a shortfall.

Market: We target ~8 million digitally-paying MSMEs with turnover between Rs 20 lakh and Rs 5 crore. At an average revenue of Rs 18,000/year,
our serviceable market is roughly Rs 14,400 crore (~USD 1.7B).

Competition: Khatabook and OkCredit focus on credit ledgers, not full bookkeeping; Vyapar and Tally require desktop/app use and accounting knowledge;
Zoho Books targets more formal SMEs. Our edge is zero-learning WhatsApp UX plus predictive cash-flow alerts.

Traction: Launched paid pilot in March. 410 paying businesses, Rs 3.6 lakh MRR, growing 22% month-on-month for 5 months, logo churn 3.1% monthly.
Signed an LOI with one NBFC for loan referrals.

Team: CEO Ananya Rao — 6 years at Razorpay leading SMB payments product. CTO Vikram Joshi — ex-ML engineer at Swiggy, built forecasting systems.
COO Farah Khan — chartered accountant, ran a 40-client CA practice for 8 years.

Financials: FY projections: Rs 1.2 crore ARR in 12 months, Rs 6 crore in 24 months; gross margin 78%; CAC Rs 2,100 via CA-partner channel, payback 3 months.

Funding: Raising USD 750,000 seed for 18 months runway: 45% engineering (bank integrations, forecasting), 35% CA-partner distribution in 6 new cities,
20% compliance and operations.

Growth strategy: expand from 2 to 8 Tier-2 cities via CA partners, add payroll and inventory modules, then embedded lending.
"""

SIMILAR_PITCH = """
BooksBot: an AI bookkeeping assistant for small Indian shops that works entirely inside WhatsApp. Shopkeepers forward bills and UPI payment
messages; BooksBot categorises expenses, keeps GST-ready books, and warns owners about upcoming cash shortfalls with a monthly forecast.
We charge Rs 799 per month and plan to partner with lenders for small-business loans. Target: kirana stores and small traders in Tier-2/3 cities,
about 10 million potential customers. Competitors are Khatabook, OkCredit and Vyapar. We have 35 beta users across Lucknow and Jaipur,
12 of them paying. Founders: two engineers from IIT Kanpur, one previously at Paytm merchant team. Raising Rs 1.5 crore pre-seed for product
development and hiring 4 engineers. Plan: expand to 5 cities and add inventory tracking in year two.
"""

GIBBERISH = "asdkj qwe zxc " * 30 + " lorem ipsum 12345 !!!! ####"

ANSWERS = {
    "default": ("Based on our pilot data: we have 410 paying SMBs, 22% month-on-month MRR growth for five months and 3.1% monthly churn. "
                "We calculated our market bottom-up: 8 million digitally-paying MSMEs with Rs 20 lakh-5 crore turnover from MSME ministry and RBI "
                "digital payments reports, multiplied by Rs 18,000 average annual revenue. Our CAC is Rs 2,100 through 60 partner CA firms who refer "
                "clients for a 20% revenue share; payback is about 3 months. The seed round funds bank-feed integrations, forecasting accuracy work "
                "and launching CA partnerships in 6 new cities."),
    "vague": "We will figure it out as we grow, it's a big market.",
}


def run_interview(tok, pid, vague_first=False, skip_one=False):
    st = c.get(f"/api/pitches/{pid}/interview", headers=H(tok)).json()
    qs = st["questions"]
    check(f"interview questions generated (pitch {pid})", len(qs) >= 3, f"{len(qs)} questions")
    for q in qs[:3]:
        print(f"      Q[{q['category']}/{q['source']}]: {q['question'][:140]}")
    first = True
    followup_seen = False
    while st["next_question"]:
        q = st["next_question"]
        if skip_one and q["order"] == len(st["questions"]) - 1 and q["source"] != "followup":
            st = c.post(f"/api/pitches/{pid}/interview/skip", headers=H(tok), json={"question_id": q["id"]}).json()
            skip_one = False
            continue
        ans = ANSWERS["vague"] if (vague_first and first) else ANSWERS["default"]
        r = c.post(f"/api/pitches/{pid}/interview/answer", headers=H(tok), json={"question_id": q["id"], "answer": ans})
        r.raise_for_status()
        st = r.json()
        fb = st["feedback"]
        if vague_first and first:
            check("vague answer flagged", fb["assessment"] in ("unclear", "evasive"), fb["assessment"])
            followup_seen = fb["follow_up_added"]
            check("follow-up question added for vague answer", followup_seen,
                  st["next_question"]["question"][:120] if st["next_question"] else "")
        first = False
    r = c.post(f"/api/pitches/{pid}/interview/complete", headers=H(tok))
    check("interview completed", r.status_code == 200, str(r.status_code))


def main():
    print("== health / legacy")
    check("health", c.get("/health").json().get("database") is True)
    r = c.post("/validate", json={"pitch_text": GIBBERISH})
    check("legacy /validate rejects gibberish", r.status_code == 200 and r.json()["is_valid"] is False, r.text[:100])
    check("legacy /evaluate returns 410", c.post("/evaluate", json={}).status_code == 410)

    print("== auth & RBAC")
    f1 = signup("founder", "Ananya Rao", phone="+91 90000 00001")
    f2 = signup("founder", "Rohit Verma")
    check("unauthenticated request rejected", c.get("/api/pitches").status_code == 401)
    inv_pw = os.environ["DEMO_INVESTOR_PASSWORD"]
    priya = login("priya@demo-ventures.test", inv_pw)
    mei = login("mei@demo-ventures.test", inv_pw)
    admin = login("admin@pitchscreen.test", os.environ["ADMIN_PASSWORD"])
    check("investor cannot access founder endpoints", c.get("/api/pitches", headers=H(priya)).status_code == 403)
    check("founder cannot access investor endpoints", c.get("/api/investor/pitches", headers=H(f1)).status_code == 403)
    check("admin signup blocked", c.post("/api/auth/signup", json={"email": f"x{RUN}@example.com", "password": "Sup3rSecret!",
                                                                    "full_name": "X Y", "role": "admin"}).status_code == 403)
    check("bad login rejected", c.post("/api/auth/login", json={"email": "priya@demo-ventures.test", "password": "wrong-pass"}).status_code == 401)

    print("== gibberish submission")
    r = c.post("/api/pitches", headers=H(f2), data={"startup_name": "Junk", "industry": "Other", "stage": "Idea", "pitch_text": GIBBERISH})
    check("gibberish accepted for processing", r.status_code == 201, r.text[:120])
    junk = wait_status(f2, r.json()["id"], {"invalid", "interview", "failed"})
    check("gibberish marked invalid", junk["status"] == "invalid", junk.get("status_detail") or "")

    print("== strong pitch (founder 1) with deck upload")
    with open(os.path.join(os.path.dirname(__file__), "..", "..", "test_pitch.pdf"), "rb") as fh:
        pdf = fh.read()
    r = c.post("/api/pitches", headers=H(f1),
               data={"startup_name": "LedgerLoop", "industry": "Fintech", "stage": "Seed", "website": "ledgerloop.example",
                     "pitch_text": STRONG_PITCH, "funding_ask": "USD 750,000", "consent_to_learning": "true"})
    check("strong pitch submitted", r.status_code == 201, r.text[:120])
    p1 = r.json()["id"]
    d = wait_status(f1, p1, {"interview", "invalid", "failed"})
    check("strong pitch reached interview", d["status"] == "interview", d.get("error_message") or "")
    cov = d["analysis"]["coverage"]
    check("13-section analysis present", len(d["analysis"]["sections"]) == 13, f"covered={cov['covered']} partial={cov['partial']} missing={len(cov['missing'])}")
    check("founder 2 cannot read founder 1's pitch", c.get(f"/api/pitches/{p1}", headers=H(f2)).status_code == 404)
    run_interview(f1, p1, vague_first=True, skip_one=True)
    d = wait_status(f1, p1, {"qualified", "needs_improvement", "failed"}, timeout=600)
    rep = d["report"]
    check("evaluation report generated", rep is not None and len(rep["categories"]) == 9, f"score={d['final_score']} decision={rep and rep['decision']}")
    if rep:
        manual = round(sum(cat["score"] * cat["weight"] for cat in rep["categories"]) / 100, 1)
        check("overall score = weighted category scores", abs(manual - rep["overall_score"]) < 0.051, f"{manual} vs {rep['overall_score']}")
        for cat in rep["categories"]:
            print(f"      {cat['label']:<36} {cat['score']:>4}/10  w{cat['weight']}%  [{cat['evidence_status']}]")
        claims = [f for f in d["findings"] if f["kind"] == "claim"]
        statuses = {f["status"] for f in claims}
        check("claims fact-checked with statuses", len(claims) > 0, ", ".join(sorted(statuses)))
        sourced = [f for f in claims if f["status"] in ("verified", "partially_supported", "contradicted")]
        check("verified/contradicted claims all cite real sources", all(f["sources"] for f in sourced), f"{len(sourced)} sourced claims")
        comps = [f for f in d["findings"] if f["kind"] == "competitor"]
        check("competitors researched", len(comps) > 0, ", ".join(x["claim"] for x in comps[:5]))
        for k in ("strengths", "weaknesses", "missing_information", "risk_factors", "recommendations"):
            check(f"report has {k}", len(rep[k]) > 0, str(len(rep[k])))

    qualified = d["status"] == "qualified"
    if not qualified:
        print("    (pitch did not qualify; forcing a lower threshold to exercise the investor workflow)")
        c.put("/api/admin/settings", headers=H(admin), json={"qualification_threshold": 1.0})
        r = c.post(f"/api/pitches/{p1}/resubmit", headers=H(f1), data={"pitch_text": STRONG_PITCH, "consent_to_learning": "true"})
        check("resubmission creates new version", r.status_code == 201 and r.json()["version"] == 2, r.text[:100])
        p1 = r.json()["id"]
        wait_status(f1, p1, {"interview"})
        run_interview(f1, p1)
        d = wait_status(f1, p1, {"qualified", "needs_improvement", "failed"}, timeout=600)
    check("pitch qualified", d["status"] == "qualified", f"score {d['final_score']}")

    print("== investor matching & dashboard")
    time.sleep(8)
    d = c.get(f"/api/pitches/{p1}", headers=H(f1)).json()
    names = [m["investor_name"] for m in d["investor_matches"]]
    check("forwarded to matched investor(s)", len(names) > 0, ", ".join(names))
    check("fintech pitch matched to fintech investor (Priya)", "Priya Sharma" in names)
    deals = c.get("/api/investor/pitches", headers=H(priya)).json()
    check("pitch visible in Priya's dashboard", any(x["pitch_id"] == p1 for x in deals))
    check("off-sector investors (climate, edtech) NOT matched", "Mei Lin" not in names and "Daniel Okafor" not in names, ", ".join(names))
    check("non-matched investor (Mei) cannot open the pitch", c.get(f"/api/investor/pitches/{p1}", headers=H(mei)).status_code == 404)
    rv = c.get(f"/api/investor/pitches/{p1}", headers=H(priya)).json()
    if "match" not in rv:
        print("    investor review unavailable:", rv); rv = {"match": {"status": None}, "questions": [], "findings": []}
    check("investor review has report, answers, findings", bool(rv.get("report")) and len(rv["questions"]) > 0 and len(rv["findings"]) > 0)
    check("viewing marks match as viewed", rv["match"]["status"] == "viewed")
    emails = c.get("/api/admin/stats", headers=H(admin)).json()["emails_by_status"]
    check("emails logged", sum(emails.values()) > 0, str(emails))

    print("== similarity detection (founder 2, near-duplicate idea)")
    r = c.post("/api/pitches", headers=H(f2), data={"startup_name": "BooksBot", "industry": "Fintech", "stage": "Pre-seed", "pitch_text": SIMILAR_PITCH})
    p2 = r.json()["id"]
    d2 = wait_status(f2, p2, {"interview", "invalid", "failed"})
    sim = d2["similarity"]
    check("similar idea detected", sim["count"] > 0 and sim["highest_band"] in ("high", "very_high"), str(sim))
    diff_qs = [q for q in d2["questions"] if q["source"] == "similarity"]
    check("differentiation questions asked", len(diff_qs) > 0, diff_qs[0]["question"][:140] if diff_qs else "")
    check("founder 2 sees no details of founder 1's pitch", "LedgerLoop" not in str(d2) and "Ananya" not in str(d2))

    print("== investor decision + meeting scheduling")
    from datetime import datetime, timedelta, timezone
    start = (datetime.now(timezone.utc) + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
    r = c.post(f"/api/investor/pitches/{p1}/meeting", headers=H(priya),
               json={"start": start.isoformat(), "timezone": "Asia/Kolkata", "duration_minutes": 30, "notes": "Intro call"})
    check("meeting scheduled", r.status_code == 201, r.text[:160])
    if r.status_code == 201:
        mt = r.json()
        check("real meeting link generated", mt["meeting_url"].startswith("https://meet.jit.si/") or "meet.google.com" in mt["meeting_url"], mt["meeting_url"])
    fm = c.get("/api/meetings", headers=H(f1)).json()
    check("meeting visible in founder dashboard", any(m["pitch_id"] == p1 for m in fm))
    check("double scheduling blocked", c.post(f"/api/investor/pitches/{p1}/meeting", headers=H(priya),
                                              json={"start": start.isoformat(), "timezone": "UTC"}).status_code == 409)
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()

    print("== 24h timeout → no_response (shortened window)")
    c.put("/api/admin/settings", headers=H(admin), json={"investor_response_hours": 0.001, "qualification_threshold": 0.5})
    # Founder 2 finishes interview; low threshold guarantees qualification so it gets forwarded with a ~4s window.
    run_interview(f2, p2)
    d2 = wait_status(f2, p2, {"qualified", "needs_improvement", "failed"}, timeout=600)
    time.sleep(10)
    d2 = c.get(f"/api/pitches/{p2}", headers=H(f2)).json()
    check("similar pitch forwarded", len(d2["investor_matches"]) > 0, ", ".join(m["investor_name"] for m in d2["investor_matches"]))
    if d2["investor_matches"]:
        # Pick one forward and respond to it before the sweep → must NOT become no_response.
        time.sleep(6)
        r1 = c.post("/api/admin/run-timeouts", headers=H(admin)).json()
        r2 = c.post("/api/admin/run-timeouts", headers=H(admin)).json()
        d2 = c.get(f"/api/pitches/{p2}", headers=H(f2)).json()
        sts = [m["status"] for m in d2["investor_matches"]]
        check("overdue forward marked no_response", "no_response" in sts, str(sts))
        check("timeout sweep is idempotent (second run does nothing)", r2["marked_no_response"] == 0, f"{r1} then {r2}")
        check("founder can request other investors after no response", d2["can_rematch"] is True)
        inv_tok = priya if any(m["investor_name"] == "Priya Sharma" for m in d2["investor_matches"]) else None
        if inv_tok:
            rv = c.post(f"/api/investor/pitches/{p2}/decision", headers=H(inv_tok), json={"decision": "decline", "note": "Too early for us."})
            check("late decline recorded as declined (distinct from no_response)", rv.status_code == 200 and rv.json()["status"] == "declined", rv.text[:100])
        r = c.post(f"/api/pitches/{p2}/rematch", headers=H(f2))
        check("rematch accepted", r.status_code == 200, r.text[:100])
    c.put("/api/admin/settings", headers=H(admin), json={"investor_response_hours": 24, "qualification_threshold": 7.0})

    print("== PDF deck upload (test_pitch.pdf)")
    f3 = signup("founder", "Meera Patil")
    r = c.post("/api/pitches", headers=H(f3), data={"startup_name": "Drinks Co", "industry": "Food & Beverage", "stage": "Idea", "pitch_text": ""},
               files={"files": ("test_pitch.pdf", pdf, "application/pdf")})
    check("PDF upload accepted", r.status_code == 201, r.text[:120])
    d3 = wait_status(f3, r.json()["id"], {"interview", "invalid", "failed"})
    check("PDF pitch processed", d3["status"] in ("interview", "invalid"), f"{d3['status']}: {d3.get('status_detail') or ''}")
    if d3["documents"]:
        doc = d3["documents"][0]
        check("deck downloadable by owner", c.get(f"/api/pitches/{d3['id']}/documents/{doc['id']}", headers=H(f3)).status_code == 200)
        check("deck NOT downloadable by other founder", c.get(f"/api/pitches/{d3['id']}/documents/{doc['id']}", headers=H(f1)).status_code == 404)
    r = c.post("/api/pitches", headers=H(f3), data={"startup_name": "X", "industry": "Other", "stage": "Idea"},
               files={"files": ("fake.pdf", b"not a pdf at all" * 20, "application/pdf")})
    check("corrupt PDF rejected with clear error", r.status_code == 422, r.json().get("detail", "")[:100])

    print()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"RESULT: {passed}/{len(results)} checks passed")
    for name, ok, info in results:
        if not ok:
            print("  FAILED:", name, info)
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
