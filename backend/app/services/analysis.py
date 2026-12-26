"""Pitch validation (genuine / relevant / complete) and the 13-section structured analysis."""
from __future__ import annotations

import re

from app.services.ai.client import SYSTEM_GUARD, generate_json, untrusted

SECTIONS = [
    ("problem_statement", "Problem statement"),
    ("proposed_solution", "Proposed solution"),
    ("business_model", "Business model"),
    ("target_audience", "Target audience"),
    ("market_opportunity", "Market opportunity"),
    ("competitor_analysis", "Competitor analysis"),
    ("unique_selling_proposition", "Unique selling proposition"),
    ("revenue_model", "Revenue model"),
    ("financial_projections", "Financial projections"),
    ("traction", "Traction and achievements"),
    ("team_background", "Team background"),
    ("funding_requirements", "Funding requirements"),
    ("growth_strategy", "Future growth strategy"),
]
SECTION_LABELS = dict(SECTIONS)


# ------------------------------------------------------------------ validation
def heuristic_check(text: str) -> tuple[bool, str | None]:
    """Cheap pre-filter before spending an AI call."""
    t = (text or "").strip()
    if len(t) < 80:
        return False, "The submission is empty or far too short to evaluate. Please describe your startup in more detail."
    words = re.findall(r"[A-Za-zÀ-ɏऀ-ॿ]{2,}", t)
    if len(words) < 25:
        return False, "The submission doesn't contain enough readable words to be a pitch."
    letters = sum(c.isalpha() for c in t)
    if letters / max(1, len(t)) < 0.45:
        return False, "The submission looks like random characters or data rather than a written pitch."
    unique_ratio = len({w.lower() for w in words}) / len(words)
    if (len(words) >= 20 and unique_ratio < 0.2) or (len(words) > 200 and unique_ratio < 0.08):
        return False, "The submission is highly repetitive and doesn't read as a genuine pitch."
    return True, None


def validate_pitch(text: str, startup_name: str, industry: str) -> dict:
    ok, reason = heuristic_check(text)
    if not ok:
        return {"is_valid": False, "category": "empty_or_gibberish", "reason": reason, "completeness": 0}

    prompt = f"""
Decide whether this submission is a genuine startup pitch that can be screened.

Declared startup name: {startup_name}
Declared industry: {industry}
{untrusted("pitch", text, 20000)}

Classify it as exactly one category:
- "genuine": describes a real product, service or business idea (quality does not matter)
- "spam": advertising, phishing, SEO text, unrelated promotion
- "gibberish": random or meaningless text
- "irrelevant": a real document but not a business pitch (e.g. homework, recipe, CV, legal contract, news article)
- "too_incomplete": a business idea is mentioned but there is almost nothing to evaluate (one vague line)

Also estimate completeness 0-100 = how many of the standard pitch elements (problem, solution, market,
business model, competition, traction, team, financials, funding ask) are at least mentioned.
A genuine but weak pitch must still be "genuine". Missing information is NOT a reason to reject.

Return JSON: {{"category": "...", "reason": "<one or two sentences addressed to the founder>", "completeness": <int>}}
"""
    data = generate_json(prompt, system=SYSTEM_GUARD, temperature=0.0, what="validate")
    category = str(data.get("category", "genuine")).lower()
    return {
        "is_valid": category == "genuine",
        "category": category,
        "reason": data.get("reason") or "",
        "completeness": int(data.get("completeness") or 0),
    }


# ------------------------------------------------------------------ analysis
def analyze_pitch(text: str, startup: dict) -> dict:
    """Structured understanding of the whole pitch. Output drives questions, similarity and scoring."""
    section_spec = "\n".join(f'    "{k}": {{"status": "covered|partial|missing", "summary": "...", "key_points": ["..."]}},' for k, _ in SECTIONS)
    prompt = f"""
You are a senior venture analyst. Read the ENTIRE pitch before answering.

Startup profile (provided by founder): name={startup.get('name')}, industry={startup.get('industry')},
stage={startup.get('stage')}, website={startup.get('website') or 'n/a'}
{untrusted("pitch", text)}

Produce a faithful structured analysis. Only use information actually present in the pitch.
If a section is absent write status "missing" and summary "Not provided in the pitch." — never guess.

Return JSON:
{{
  "sections": {{
{section_spec}
  }},
  "facets": {{
    "core_idea": "<one sentence>",
    "problem": "...", "solution": "...", "product_functionality": "...",
    "target_customers": "...", "business_model": "...", "market_industry": "...",
    "usp": "...", "geography": "..."
  }},
  "industry_normalized": "<short lowercase sector, e.g. fintech, edtech, healthtech, saas, consumer, climate, agritech, logistics, ecommerce, deeptech, food>",
  "funding_ask": "<amount and currency as stated, or null>",
  "funding_ask_usd": <number or null — only if stated, convert approximately>,
  "key_claims": [
    {{"claim": "<specific, checkable factual statement from the pitch>", "category": "market|competition|traction|financial|team|product|other"}}
  ],
  "internal_inconsistencies": ["<contradictions within the pitch itself, if any>"],
  "anonymized_summary": "<4-6 sentence neutral summary of the idea, problem, solution, customers and business model WITHOUT the company name, people's names, emails, URLs or any identifying details>",
  "one_line_description": "<one sentence description suitable for an investor email>"
}}
Limit key_claims to the 8 most important verifiable claims (market size, growth rates, customer numbers, revenue, partnerships, competitor facts).
"""
    data = generate_json(prompt, system=SYSTEM_GUARD, what="analyze")
    sections = data.get("sections") or {}
    for key, _ in SECTIONS:
        s = sections.get(key) or {}
        s.setdefault("status", "missing")
        s.setdefault("summary", "Not provided in the pitch.")
        s.setdefault("key_points", [])
        sections[key] = s
    data["sections"] = sections
    data.setdefault("facets", {})
    data.setdefault("key_claims", [])
    data.setdefault("internal_inconsistencies", [])
    data["coverage"] = {
        "covered": sum(1 for s in sections.values() if s["status"] == "covered"),
        "partial": sum(1 for s in sections.values() if s["status"] == "partial"),
        "missing": [k for k, s in sections.items() if s["status"] == "missing"],
    }
    return data
