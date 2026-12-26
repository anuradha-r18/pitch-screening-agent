"""Backwards-compatible versions of the original prototype endpoints.

Stateless endpoints keep their exact request/response contracts:
  POST /validate, /questions, /check-answers, /upload-pitch
The stateful prototype endpoints (/evaluate, /send-to-investor, /investor/confirm|decline,
/meeting-status) relied on the old schema and unauthenticated accept/decline links; they now
return 410 Gone and point at the authenticated /api/... workflow.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.core.ratelimit import rate_limit
from app.services.ai.client import SYSTEM_GUARD, AIError, AIQuotaError, generate_json, untrusted
from app.services.analysis import validate_pitch
from app.services.extraction import ExtractionError, extract_text, validate_upload

router = APIRouter(tags=["legacy"], dependencies=[Depends(rate_limit("legacy", 30, 3600))])


class TextPitchRequest(BaseModel):
    pitch_text: str


class AnswersRequest(BaseModel):
    pitch_text: str
    qa_pairs: list


def _ai_guard(fn):
    try:
        return fn()
    except AIQuotaError:
        raise HTTPException(503, "AI quota exceeded — please try again in a moment.")
    except AIError as exc:
        raise HTTPException(503, str(exc))


@router.post("/validate")
def legacy_validate(request: TextPitchRequest):
    r = _ai_guard(lambda: validate_pitch(request.pitch_text, "unknown", "unknown"))
    return {"is_valid": r["is_valid"], "reason": "Pitch is valid." if r["is_valid"] else r["reason"]}


@router.post("/questions")
def legacy_questions(request: TextPitchRequest):
    r = _ai_guard(lambda: validate_pitch(request.pitch_text, "unknown", "unknown"))
    if not r["is_valid"]:
        return {"error": f"Invalid pitch: {r['reason']}"}
    prompt = f"""You are an investor reviewing this startup pitch.
{untrusted("pitch", request.pitch_text)}
Write up to 5 specific follow-up questions about whatever is missing or unclear (market, team, traction, differentiation,
business model, financials). Reference specifics of the pitch. Return JSON: {{"questions": ["..."]}} (empty list if complete)."""
    data = _ai_guard(lambda: generate_json(prompt, system=SYSTEM_GUARD, what="legacy_questions", list_key="questions"))
    return {"questions": [q for q in data.get("questions", []) if isinstance(q, str)]}


@router.post("/check-answers")
def legacy_check_answers(request: AnswersRequest):
    incomplete = []
    pending = []
    for pair in request.qa_pairs:
        q, a = pair.get("question", ""), pair.get("answer", "")
        if not a or len(a.strip()) < 10:
            incomplete.append({"question": q, "feedback": "Answer is too short or empty. Please provide more detail."})
        else:
            pending.append({"question": q, "answer": a})
    if pending:
        prompt = f"""For each question/answer, decide whether the answer meaningfully addresses the question with real information.
{untrusted("qa", str(pending))}
Return JSON: {{"results": [{{"question": "...", "complete": true|false, "feedback": "<1-2 sentences on what is missing, if incomplete>"}}]}}"""
        data = _ai_guard(lambda: generate_json(prompt, system=SYSTEM_GUARD, what="legacy_check", list_key="results"))
        for r in data.get("results", []):
            if not r.get("complete"):
                incomplete.append({"question": r.get("question"), "feedback": r.get("feedback", "")})
    return {"all_complete": len(incomplete) == 0, "incomplete": incomplete}


@router.post("/upload-pitch")
async def legacy_upload(file: UploadFile = File(...)):
    data = await file.read()
    try:
        validate_upload(file.filename, data)
        return {"extracted_text": extract_text(file.filename, data)}
    except ExtractionError as exc:
        raise HTTPException(422, str(exc))


_GONE = "This prototype endpoint was replaced by the authenticated workflow under /api (see /docs)."


@router.post("/evaluate")
@router.post("/send-to-investor")
@router.get("/investor/confirm/{pitch_id}")
@router.get("/investor/decline/{pitch_id}")
@router.get("/meeting-status/{pitch_id}")
def legacy_gone(pitch_id: int | None = None):
    raise HTTPException(410, _GONE)
