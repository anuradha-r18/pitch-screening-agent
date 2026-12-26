"""Transparent weighted scoring.

* The model scores each category 0-10 with reasoning and an evidence status.
* "Research and claim reliability" is computed deterministically from fact-check results.
* The weighted overall score is computed in code (never trusted from the model).
"""
from __future__ import annotations

from app.models import EvidenceStatus
from app.services.ai.client import SYSTEM_GUARD, generate_json, untrusted
from app.services.analysis import SECTION_LABELS

CATEGORIES = [
    # key, label, weight (%)
    ("problem_solution", "Problem and Solution", 15),
    ("market_opportunity", "Market Opportunity", 15),
    ("business_model", "Business Model", 15),
    ("innovation_usp", "Product Innovation and USP", 10),
    ("validation_traction", "Market Validation and Traction", 15),
    ("financial_planning", "Financial Planning", 10),
    ("founding_team", "Founding Team", 10),
    ("answer_consistency", "Founder Answers and Consistency", 5),
    ("claim_reliability", "Research and Claim Reliability", 5),
]
WEIGHTS = {k: w for k, _, w in CATEGORIES}
LABELS = {k: l for k, l, _ in CATEGORIES}
AI_SCORED = [k for k, _, _ in CATEGORIES if k != "claim_reliability"]

CLAIM_POINTS = {
    EvidenceStatus.VERIFIED: 10.0,
    EvidenceStatus.PARTIAL: 7.0,
    EvidenceStatus.UNVERIFIABLE: 6.0,  # neutral: absence of public evidence is not negative evidence
    EvidenceStatus.UNSUPPORTED: 4.0,
    EvidenceStatus.CONTRADICTED: 1.0,
}


def weighted_overall(scores: dict[str, float]) -> float:
    total = sum(max(0.0, min(10.0, float(scores[k]))) * w for k, w in WEIGHTS.items())
    return round(total / sum(WEIGHTS.values()), 1)


def claim_reliability(findings: list[dict]) -> tuple[float, str, str]:
    claims = [f for f in findings if f.get("kind", "claim") == "claim"]
    if not claims:
        return 6.0, "missing", "No verifiable external claims were identified, so reliability is scored neutrally."
    pts = [CLAIM_POINTS.get(f["status"], 6.0) for f in claims]
    score = round(sum(pts) / len(pts), 1)
    counts: dict[str, int] = {}
    for f in claims:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    breakdown = ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in counts.items())
    status = "negative" if counts.get(EvidenceStatus.CONTRADICTED) else ("strong" if score >= 8 else "limited")
    return score, status, f"Computed from {len(claims)} fact-checked claims ({breakdown}). Verified=10, partial=7, unverifiable=6, unsupported=4, contradicted=1."


def _format_findings(findings: list[dict]) -> str:
    rows = []
    for f in findings:
        if f.get("kind", "claim") == "claim":
            rows.append(f"- [{f['status']}] {f['claim']} — {f.get('explanation', '')}")
    return "\n".join(rows) or "(no claims checked)"


def _format_interview(qa: list[dict]) -> str:
    rows = []
    for x in qa:
        line = f"Q ({x['category']}): {x['question']}\nA: {x['answer'] or '(skipped by founder)'}\nAI assessment: {x.get('assessment')}"
        if x.get("contradiction"):
            line += f" — CONTRADICTION: {x['contradiction'].get('detail')}"
        rows.append(line)
    return "\n\n".join(rows) or "(no interview)"


def score_pitch(
    *,
    pitch_text: str,
    startup: dict,
    analysis: dict,
    qa: list[dict],
    findings: list[dict],
    competitors: list[dict],
    similar: list[dict],
    calibration: list[dict],
) -> dict:
    sections = "\n".join(
        f"- {SECTION_LABELS.get(k, k)} [{s.get('status')}]: {s.get('summary')}" for k, s in (analysis.get("sections") or {}).items()
    )
    comp = "\n".join(f"- {c['name']}: {c['description']}{' (founder mentioned)' if c.get('mentioned_by_founder') else ' (NOT mentioned by founder)'}" for c in competitors) or "(none found)"
    sim = "\n".join(f"- similarity {s['score']}/100 ({s['band']}, {s.get('classification')}): {s.get('summary', '')}" for s in similar) or "(no similar historical pitches)"
    calib = "\n".join(
        f"- Earlier pitch (similarity {c['similarity']}): {c['summary'][:400]} → overall {c['overall_score']}/10, decision {c['decision']}, investor interest: {c['investor_interest']}"
        for c in calibration
    ) or "(no calibration examples yet)"
    keys_json = ",\n    ".join(
        f'"{k}": {{"score": <0-10, one decimal>, "evidence_status": "strong|limited|missing|negative", "reasoning": "<2-3 sentences citing specific evidence>"}}' for k in AI_SCORED
    )

    prompt = f"""
You are an investment committee analyst producing a rigorous, evidence-based screening assessment.

STARTUP: {startup.get('name')} | industry: {startup.get('industry')} | stage: {startup.get('stage')}

STRUCTURED PITCH ANALYSIS:
{sections}

ORIGINAL PITCH:
{untrusted("pitch", pitch_text, 15000)}

FOUNDER INTERVIEW (with per-answer assessments):
{untrusted("interview", _format_interview(qa), 12000)}

FACT-CHECK RESULTS (from web research):
{_format_findings(findings)}

COMPETITORS FOUND BY RESEARCH:
{comp}

SIMILAR IDEAS IN OUR HISTORICAL DATABASE (anonymized):
{sim}

CALIBRATION — similar previously evaluated pitches and real outcomes (use to keep scoring consistent, do not copy):
{calib}

SCORING RULES
- Score each category 0-10 for an early-stage investor, relative to the startup's stage ({startup.get('stage')}). 5 = average, 7 = investable quality, 9+ = exceptional.
- Distinguish MISSING evidence from NEGATIVE evidence. If information is simply missing, set evidence_status "missing" and score around 3.5-5 (not lower),
  and list it under missing_information. Only go below 3 when there is negative evidence (contradictions, unrealistic numbers, disproven claims).
- Flag unrealistic financial projections (e.g. hockey-stick growth with no traction, margins far above industry) as risks.
- Similarity to an earlier idea is not a reason to penalise by itself; judge differentiation.
- answer_consistency: quality, specificity and consistency of interview answers; penalise contradictions and evasive answers.
- Every reasoning must reference concrete evidence from the inputs. Never invent facts.

Return JSON:
{{
  "category_scores": {{
    {keys_json}
  }},
  "summary": "<3-4 sentence professional assessment>",
  "score_explanation": "<why the overall score lands where it does: main drivers up and down>",
  "strengths": ["..."],
  "weaknesses": ["..."],
  "missing_information": ["<specific information an investor would need that was not provided>"],
  "risk_factors": ["..."],
  "unsupported_claims": ["<claims made without evidence or contradicted by research>"],
  "recommendations": ["<specific, actionable improvement for the founder>"],
  "investor_summary": {{
    "headline": "<one line>",
    "business_overview": "<2-3 sentences>",
    "problem": "...", "solution": "...", "market_opportunity": "...", "business_model": "...",
    "funding_requirements": "...",
    "key_strengths": ["<top 3>"], "potential_risks": ["<top 3>"]
  }}
}}
"""
    data = generate_json(prompt, system=SYSTEM_GUARD, temperature=0.0, what="score")

    cat = data.get("category_scores") or {}
    final_categories = []
    raw_scores: dict[str, float] = {}
    for key in AI_SCORED:
        c = cat.get(key) or {}
        try:
            s = round(max(0.0, min(10.0, float(c.get("score", 0)))), 1)
        except (TypeError, ValueError):
            s = 0.0
        raw_scores[key] = s
        final_categories.append(
            {
                "key": key,
                "label": LABELS[key],
                "weight": WEIGHTS[key],
                "score": s,
                "evidence_status": c.get("evidence_status") or "limited",
                "reasoning": c.get("reasoning") or "No reasoning returned.",
            }
        )
    cr, cr_status, cr_reason = claim_reliability(findings)
    raw_scores["claim_reliability"] = cr
    final_categories.append(
        {"key": "claim_reliability", "label": LABELS["claim_reliability"], "weight": WEIGHTS["claim_reliability"], "score": cr, "evidence_status": cr_status, "reasoning": cr_reason}
    )
    final_categories.sort(key=lambda c: [k for k, _, _ in CATEGORIES].index(c["key"]))

    # Research-derived unsupported claims are always included, whatever the model said.
    unsupported = list(data.get("unsupported_claims") or [])
    for f in findings:
        if f.get("kind", "claim") == "claim" and f["status"] in (EvidenceStatus.UNSUPPORTED, EvidenceStatus.CONTRADICTED):
            label = f"{f['claim']} ({f['status'].replace('_', ' ')})"
            if label not in unsupported:
                unsupported.append(label)

    return {
        "overall_score": weighted_overall(raw_scores),
        "categories": final_categories,
        "summary": data.get("summary") or "",
        "score_explanation": data.get("score_explanation") or "",
        "strengths": data.get("strengths") or [],
        "weaknesses": data.get("weaknesses") or [],
        "missing_information": data.get("missing_information") or [],
        "risk_factors": data.get("risk_factors") or [],
        "unsupported_claims": unsupported,
        "recommendations": data.get("recommendations") or [],
        "investor_summary": data.get("investor_summary") or {},
    }
