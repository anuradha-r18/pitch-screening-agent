"""External research & fact verification (Tavily web search + Gemini judgement).

Anti-hallucination design:
* The model never produces URLs. It can only cite search results by index; we map indices back
  to the real URLs returned by the search API and drop anything else.
* If search is unavailable, claims are recorded as "unverifiable" — never as verified.
"""
from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings
from app.models import EvidenceStatus
from app.services.ai.client import SYSTEM_GUARD, generate_json

log = logging.getLogger(__name__)

CLAIM_PRIORITY = {"market": 0, "traction": 1, "financial": 2, "competition": 3, "team": 4, "product": 5, "other": 6}


class SearchUnavailable(Exception):
    pass


def _tavily():
    if not settings.TAVILY_API_KEY:
        raise SearchUnavailable("TAVILY_API_KEY not configured")
    from tavily import TavilyClient

    return TavilyClient(api_key=settings.TAVILY_API_KEY)


def web_search(query: str, max_results: int = 4) -> list[dict]:
    client = _tavily()
    last = None
    for _ in range(2):
        try:
            res = client.search(query=query[:380], max_results=max_results, search_depth="basic")
            return [
                {"title": r.get("title") or r.get("url"), "url": r.get("url"), "snippet": (r.get("content") or "")[:600]}
                for r in res.get("results", [])
                if r.get("url")
            ]
        except Exception as exc:  # noqa: BLE001
            last = exc
    raise SearchUnavailable(str(last))


def select_claims(analysis: dict, extra_claims: list[str] | None = None) -> list[dict]:
    claims = [c for c in (analysis.get("key_claims") or []) if c.get("claim")]
    claims.sort(key=lambda c: CLAIM_PRIORITY.get(c.get("category", "other"), 6))
    for c in extra_claims or []:
        claims.append({"claim": c, "category": "other"})
    seen, out = set(), []
    for c in claims:
        key = c["claim"].strip().lower()
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out[: settings.RESEARCH_MAX_CLAIMS]


def verify_claims(claims: list[dict], context: str) -> list[dict]:
    """Search for every claim in parallel, then judge them all in one AI call."""
    if not claims:
        return []
    try:
        with ThreadPoolExecutor(max_workers=4) as ex:
            searches = list(ex.map(lambda c: web_search(c["claim"]), claims))
    except SearchUnavailable as exc:
        log.warning("web research unavailable: %s", exc)
        return [
            {
                **c,
                "status": EvidenceStatus.UNVERIFIABLE,
                "explanation": "External web research was unavailable, so this claim could not be independently checked.",
                "sources": [],
                "confidence": 0.0,
            }
            for c in claims
        ]

    blocks = []
    for i, (c, results) in enumerate(zip(claims, searches)):
        src = "\n".join(f"  [{i}.{j}] {r['title']} — {r['url']}\n      {r['snippet']}" for j, r in enumerate(results)) or "  (no results)"
        blocks.append(f"CLAIM {i}: {c['claim']}\nSEARCH RESULTS:\n{src}")

    prompt = f"""
You are a rigorous fact-checker for an investment screening platform.
Startup context: {context}

For each claim, judge it ONLY against its own search results below. Do not use outside knowledge to mark something verified.
Statuses:
- "verified": the results clearly support the claim (numbers match within a reasonable margin)
- "partially_supported": results support part of it, or similar but not identical figures/sources
- "unsupported": results are relevant but give no support for the specific claim
- "contradicted": results clearly conflict with the claim (e.g. much smaller market, competitor exists that they deny)
- "unverifiable": the claim is internal/private (e.g. own revenue, own customers) or results are irrelevant — cannot be independently checked

Missing evidence is NOT negative evidence: use "unverifiable"/"unsupported" rather than "contradicted" unless results genuinely conflict.

{chr(10).join(blocks)}

Return JSON: {{"results": [{{"index": <claim index>, "status": "...", "explanation": "<1-2 sentences citing what the sources say>", "source_refs": ["<i.j ids of the results you relied on>"], "confidence": <0.0-1.0>}}]}}
"""
    data = generate_json(prompt, system=SYSTEM_GUARD, what="verify_claims", list_key="results")
    by_index = {int(r.get("index", -1)): r for r in data.get("results", []) if str(r.get("index", "")).lstrip("-").isdigit()}
    out = []
    for i, (c, results) in enumerate(zip(claims, searches)):
        r = by_index.get(i, {})
        status = r.get("status") if r.get("status") in EvidenceStatus.ALL else EvidenceStatus.UNVERIFIABLE
        sources = []
        for ref in r.get("source_refs") or []:
            try:
                ci, sj = (int(x) for x in str(ref).split("."))
            except ValueError:
                continue
            if ci == i and 0 <= sj < len(results):
                sources.append(results[sj])
        if status in (EvidenceStatus.VERIFIED, EvidenceStatus.PARTIAL, EvidenceStatus.CONTRADICTED) and not sources:
            # A judgement without any real citation can't be trusted.
            status = EvidenceStatus.UNSUPPORTED if results else EvidenceStatus.UNVERIFIABLE
        out.append(
            {
                **c,
                "status": status,
                "explanation": r.get("explanation") or "No assessment returned.",
                "sources": sources,
                "confidence": float(r.get("confidence") or 0.0),
            }
        )
    return out


def research_competitors(analysis: dict, pitch_text: str = "") -> list[dict]:
    f = analysis.get("facets") or {}
    idea = f.get("core_idea") or analysis.get("one_line_description") or ""
    if not idea:
        return []
    try:
        results = web_search(f"competitors and alternatives to: {idea}", max_results=6)
    except SearchUnavailable:
        return []
    src = "\n".join(f"[{j}] {r['title']} — {r['url']}\n    {r['snippet']}" for j, r in enumerate(results))
    claimed = (analysis.get("sections") or {}).get("competitor_analysis", {}).get("summary", "")
    prompt = f"""
A startup is building: {idea}
What the founder says about competitors: {claimed}

From ONLY these search results, list real existing companies/products that compete with or substitute for this startup.
{src}

Return JSON: {{"competitors": [{{"name": "...", "description": "<one line>", "source_refs": [<result indices>], "mentioned_by_founder": <true|false>}}]}}
Return an empty list if the results don't name real competitors. Max 6.
"""
    try:
        data = generate_json(prompt, system=SYSTEM_GUARD, what="competitors", list_key="competitors")
    except Exception as exc:  # noqa: BLE001
        log.warning("competitor research failed: %s", exc)
        return []
    out = []
    for c in data.get("competitors", [])[:6]:
        if not isinstance(c, dict):
            continue
        idx = []
        for j in c.get("source_refs") or []:
            try:
                idx.append(int(str(j).strip("[] ")))
            except ValueError:
                continue
        sources = [results[j] for j in dict.fromkeys(idx) if 0 <= j < len(results)]
        if c.get("name") and sources:
            # Decide "mentioned by founder" from the actual pitch text, not the model's guess.
            first_word = re.split(r"[\s(]", c["name"].strip())[0]
            mentioned = bool(pitch_text) and (c["name"].lower() in pitch_text.lower() or (len(first_word) > 3 and re.search(rf"\b{re.escape(first_word)}\b", pitch_text) is not None))
            out.append({"name": c["name"], "description": c.get("description", ""), "sources": sources, "mentioned_by_founder": mentioned})
    return out
