"""AI founder interview: contextual question generation, answer assessment, follow-ups and
contradiction detection against the original pitch and earlier answers."""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import FounderAnswer, InterviewQuestion, PitchSubmission, SimilarityMatch
from app.services.ai.client import SYSTEM_GUARD, AIError, generate_json, untrusted
from app.services.analysis import SECTION_LABELS

log = logging.getLogger(__name__)

QUESTION_CATEGORIES = list(SECTION_LABELS.keys()) + ["differentiation", "consistency"]


def _analysis_digest(analysis: dict) -> str:
    lines = []
    for key, sec in (analysis.get("sections") or {}).items():
        lines.append(f"- {SECTION_LABELS.get(key, key)} [{sec.get('status')}]: {sec.get('summary')}")
    if analysis.get("internal_inconsistencies"):
        lines.append("Internal inconsistencies noticed: " + "; ".join(analysis["internal_inconsistencies"]))
    if analysis.get("key_claims"):
        lines.append("Key claims: " + "; ".join(c.get("claim", "") for c in analysis["key_claims"]))
    return "\n".join(lines)


def generate_initial_questions(pitch: PitchSubmission, similar: list[SimilarityMatch]) -> list[dict]:
    analysis = pitch.analysis or {}
    n = settings.INITIAL_QUESTIONS
    prompt = f"""
You are an experienced early-stage investor preparing a screening interview with a founder.
You have read the entire pitch. Here is your structured analysis of it:
{_analysis_digest(analysis)}

Original pitch for reference:
{untrusted("pitch", pitch.full_text, 15000)}

Write {n} interview questions that an experienced investor would actually ask THIS founder.
Rules:
- Every question must reference specifics of this pitch (their product, numbers, customers, claims). No generic questions.
- Prioritise: (1) sections that are missing or partial, (2) claims that need evidence (how was the market size calculated? source of traction numbers?),
  (3) internal inconsistencies, (4) the riskiest assumptions of the business.
- One topic per question, concise, professional, direct.
- Order from most to least important.

Return JSON: {{"questions": [{{"question": "...", "category": "<one of: {', '.join(QUESTION_CATEGORIES)}>", "rationale": "<why an investor asks this, 1 sentence>"}}]}}
"""
    data = generate_json(prompt, system=SYSTEM_GUARD, temperature=0.4, what="questions", list_key="questions")
    questions = [q for q in (data.get("questions") or []) if q.get("question")][:n]

    # Similarity-driven differentiation questions (anonymized).
    high = [m for m in similar if m.band in ("high", "very_high")]
    if high:
        seen = set()
        for m in high[:2]:
            for q in (m.comparison or {}).get("differentiation_questions", [])[:2]:
                if q and q not in seen:
                    seen.add(q)
                    questions.append(
                        {
                            "question": q,
                            "category": "differentiation",
                            "rationale": "A highly similar idea exists in our historical database; we want to understand your differentiation.",
                            "source": "similarity",
                        }
                    )
        if not seen:
            questions.append(
                {
                    "question": "We have previously seen a very similar startup idea. How is your solution different, and why would customers choose yours instead?",
                    "category": "differentiation",
                    "rationale": "High similarity with an earlier submission.",
                    "source": "similarity",
                }
            )
    return questions[: settings.MAX_INTERVIEW_QUESTIONS]


def persist_questions(db: Session, pitch: PitchSubmission, questions: list[dict]) -> None:
    start = len(pitch.questions)
    for i, q in enumerate(questions):
        db.add(
            InterviewQuestion(
                pitch_id=pitch.id,
                order_index=start + i,
                question=q["question"].strip(),
                category=q.get("category") if q.get("category") in QUESTION_CATEGORIES else "consistency",
                rationale=q.get("rationale"),
                source=q.get("source", "initial"),
            )
        )
    db.flush()


def _history(pitch: PitchSubmission, exclude_id: int | None = None) -> str:
    rows = []
    for q in pitch.questions:
        if q.id == exclude_id or not q.answer:
            continue
        rows.append(f"Q: {q.question}\nA: {q.answer.answer}")
    return "\n\n".join(rows) or "(no previous answers)"


def assess_answer(pitch: PitchSubmission, question: InterviewQuestion, answer: str, allow_followup: bool) -> dict:
    prompt = f"""
You are an experienced investor conducting a screening interview.

Structured analysis of the founder's pitch:
{_analysis_digest(pitch.analysis or {})}

Original pitch:
{untrusted("pitch", pitch.full_text, 12000)}

Earlier interview answers:
{untrusted("previous_answers", _history(pitch, question.id), 8000)}

Current question: {question.question}
Founder's answer:
{untrusted("answer", answer, 4000)}

Assess the answer:
- "sufficient": addresses the question with concrete, specific information
- "unclear": partially answers, vague, or lacks specifics/evidence
- "evasive": avoids the question or gives a non-answer
- "contradictory": conflicts with the pitch or with an earlier answer (quote both sides)

{"If the answer is unclear, evasive or contradictory, write ONE sharp follow-up question that targets exactly what is missing or inconsistent." if allow_followup else "Do NOT write a follow-up question (limit reached); set follow_up_question to null."}
Do not ask a follow-up for sufficient answers.

Return JSON:
{{
  "assessment": "sufficient|unclear|evasive|contradictory",
  "notes": "<1-2 sentences: what was good or what is missing>",
  "contradiction": {{"detected": <true|false>, "detail": "<what conflicts>", "pitch_says": "<quote/paraphrase from pitch or earlier answer>", "answer_says": "<quote/paraphrase from answer>"}},
  "new_information": ["<facts from this answer that were not in the pitch>"],
  "follow_up_question": "<string or null>"
}}
"""
    return generate_json(prompt, system=SYSTEM_GUARD, what="assess_answer")


def record_answer(db: Session, pitch: PitchSubmission, question: InterviewQuestion, answer_text: str) -> dict:
    """Store an answer, assess it with AI (gracefully degrading), and add a follow-up if needed."""
    followups_for_root = sum(1 for q in pitch.questions if q.parent_question_id == (question.parent_question_id or question.id))
    total = len(pitch.questions)
    allow_followup = followups_for_root < 1 and total < settings.MAX_INTERVIEW_QUESTIONS and question.source != "followup"

    result: dict = {"assessment": "not_assessed", "notes": None, "contradiction": None, "follow_up_question": None}
    ai_error = None
    try:
        result = assess_answer(pitch, question, answer_text, allow_followup)
    except AIError as exc:
        ai_error = str(exc)
        log.warning("answer assessment unavailable for pitch %s: %s", pitch.id, exc)

    assessment = str(result.get("assessment") or "not_assessed").lower()
    contradiction = result.get("contradiction") if (result.get("contradiction") or {}).get("detected") else None
    ans = FounderAnswer(
        question_id=question.id,
        pitch_id=pitch.id,
        answer=answer_text.strip(),
        assessment=assessment,
        assessment_notes=result.get("notes"),
        contradiction=contradiction,
    )
    db.add(ans)
    question.status = "answered"

    follow_up = None
    fq = result.get("follow_up_question")
    if allow_followup and fq and assessment in ("unclear", "evasive", "contradictory"):
        follow_up = InterviewQuestion(
            pitch_id=pitch.id,
            order_index=question.order_index,  # re-ordered below
            question=str(fq).strip(),
            category=question.category,
            rationale=result.get("notes"),
            source="followup",
            parent_question_id=question.parent_question_id or question.id,
        )
        # Insert the follow-up right after the current question.
        for q in pitch.questions:
            if q.order_index > question.order_index:
                q.order_index += 1
        follow_up.order_index = question.order_index + 1
        db.add(follow_up)
    db.flush()
    return {"answer": ans, "follow_up": follow_up, "ai_error": ai_error}


def next_question(pitch: PitchSubmission) -> InterviewQuestion | None:
    pending = [q for q in pitch.questions if q.status == "pending"]
    return min(pending, key=lambda q: q.order_index) if pending else None
