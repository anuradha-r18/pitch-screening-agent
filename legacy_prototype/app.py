from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="AI Pitch Screening Agent")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from pydantic import BaseModel
import shutil
import os
from database import save_pitch_to_db, get_db
from fastapi import Depends
from sqlalchemy.orm import Session

from extract_text import extract_pitch_text
from main import check_pitch_valid, generate_followup_questions, check_answers_complete
from rag import find_similar_pitches
from web_research import research_pitch
from scoring import score_pitch
from decision import make_decision

from email_service import send_pitch_to_investor, send_decision_to_founder
from models import Meeting, Pitch, Investor, Founder, Score
from datetime import datetime, timedelta

BASE_URL = os.getenv("BASE_URL", "http://localhost:3001")



# ===== Models (Data Shapes) =====

class TextPitchRequest(BaseModel):
    pitch_text: str

class AnswersRequest(BaseModel):
    pitch_text: str
    qa_pairs: list


class InvestorRequest(BaseModel):
    pitch_id: int
    investor_email: str
    investor_name: str
    founder_name: str
    founder_email: str 


# ===== Endpoints =====

@app.get("/")
def home():
    return {"message": "AI Pitch Screening Agent is running!"}


@app.post("/validate")
def validate_pitch(request: TextPitchRequest):
    """Step 1: Check if pitch is valid"""
    try:
        is_valid, reason = check_pitch_valid(request.pitch_text)
        return {"is_valid": is_valid, "reason": reason}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/questions")
def get_questions(request: TextPitchRequest):
    """Step 2: Generate follow-up questions"""
    is_valid, reason = check_pitch_valid(request.pitch_text)

    if not is_valid:
        return {"error": f"Invalid pitch: {reason}"}

    questions = generate_followup_questions(request.pitch_text)
    return {"questions": questions}


@app.post("/check-answers")
def check_answers(request: AnswersRequest):
    """Step 3: Check if answers are complete"""
    incomplete = check_answers_complete(request.qa_pairs)
    return {
        "all_complete": len(incomplete) == 0,
        "incomplete": incomplete
    }

@app.post("/evaluate")
def evaluate_pitch(request: AnswersRequest, db: Session = Depends(get_db)):
    try:
        pitch_text = request.pitch_text
        qa_pairs = request.qa_pairs

        # Step 1: Validate
        is_valid, reason = check_pitch_valid(pitch_text)
        if not is_valid:
            return {"decision": "REJECTED_EARLY", "reason": reason}

        # Step 2: RAG
        similar_pitches = find_similar_pitches(pitch_text)

        # Step 3: Web research
        research_data = research_pitch(pitch_text)
        research_results = research_data["claim_results"]
        competitors = research_data["competitor_data"]["competitors"]

        # Step 4: Score
        scores = score_pitch(
            pitch_text, qa_pairs, similar_pitches,
            research_results, competitors
        )

        # Step 5: Decision
        result = make_decision(scores, research_results, competitors)

        # Step 6: Database mein save karo 👈 naya
        pitch_id = save_pitch_to_db(
            db=db,
            pitch_text=pitch_text,
            founder_name=qa_pairs[0].get("founder_name", "Unknown"),
            founder_email=qa_pairs[0].get("founder_email", "unknown@email.com"),
            qa_pairs=qa_pairs,
            research_results=research_results,
            similar_pitches=similar_pitches,
            scores=scores,
            decision=result["decision"],
            competitors=competitors
        )

        return {
            "pitch_id": pitch_id,
            "scores": scores,
            "decision": result["decision"],
            "final_score": result["final_score"],
            "message": result["message"],
            "feedback": result["feedback"],
            "competitors_found": competitors
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/upload-pitch")
async def upload_pitch(file: UploadFile = File(...)):
    """Upload a PDF or PPTX file and extract text"""

    # Save uploaded file temporarily
    temp_path = f"temp_{file.filename}"
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        text = extract_pitch_text(temp_path)
        return {"extracted_text": text}
    finally:
        # Always delete temp file after extraction
        os.remove(temp_path)



@app.post("/send-to-investor")
def send_to_investor(request: InvestorRequest, db: Session = Depends(get_db)):
    try:
        pitch = db.query(Pitch).filter(Pitch.id == request.pitch_id).first()
        if not pitch:
            raise HTTPException(status_code=404, detail="Pitch not found")

        score = db.query(Score).filter(Score.pitch_id == request.pitch_id).first()
        deadline = datetime.utcnow() + timedelta(hours=48)

        meeting = db.query(Meeting).filter(Meeting.pitch_id == request.pitch_id).first()
        if meeting:
            meeting.deadline = deadline
            db.commit()

        send_pitch_to_investor(
            investor_email=request.investor_email,
            investor_name=request.investor_name,
            founder_name=request.founder_name,
            pitch_text=pitch.pitch_text,
            scores={
                "market_score": score.market_score,
                "team_score": score.team_score,
                "traction_score": score.traction_score,
                "uniqueness_score": score.uniqueness_score,
                "final_score": score.final_score
            },
            research_results=[],
            competitors=[],
            pitch_id=request.pitch_id,
            deadline=deadline
        )

        return {"message": "Pitch sent to investor!", "deadline": deadline}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/investor/confirm/{pitch_id}")
def investor_confirm(pitch_id: int, db: Session = Depends(get_db)):
    try:
        from fastapi.responses import RedirectResponse

        meeting = db.query(Meeting).filter(Meeting.pitch_id == pitch_id).first()
        if not meeting:
            raise HTTPException(status_code=404, detail="Meeting not found")

        meeting.status = "confirmed"
        meeting.scheduled_time = datetime.utcnow() + timedelta(days=2)
        meeting.calendar_link = "https://meet.google.com/new"
        db.commit()

        pitch = db.query(Pitch).filter(Pitch.id == pitch_id).first()
        founder = db.query(Founder).filter(Founder.id == pitch.founder_id).first()
        score = db.query(Score).filter(Score.pitch_id == pitch_id).first()

        send_decision_to_founder(
            founder_email=founder.email,
            founder_name=founder.name,
            decision="ACCEPT",
            scores={
                "final_score": score.final_score,
                "market_score": score.market_score,
                "team_score": score.team_score,
                "traction_score": score.traction_score,
                "uniqueness_score": score.uniqueness_score
            },
            feedback=[]
        )

        return RedirectResponse(url=f"{BASE_URL}/meeting-confirmed/{pitch_id}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/investor/decline/{pitch_id}")
def investor_decline(pitch_id: int, db: Session = Depends(get_db)):
    try:
        from fastapi.responses import RedirectResponse

        meeting = db.query(Meeting).filter(Meeting.pitch_id == pitch_id).first()
        if meeting:
            meeting.status = "declined"
            db.commit()

        pitch = db.query(Pitch).filter(Pitch.id == pitch_id).first()
        founder = db.query(Founder).filter(Founder.id == pitch.founder_id).first()
        score = db.query(Score).filter(Score.pitch_id == pitch_id).first()

        send_decision_to_founder(
            founder_email=founder.email,
            founder_name=founder.name,
            decision="REJECT",
            scores={
                "final_score": score.final_score,
                "market_score": score.market_score,
                "team_score": score.team_score,
                "traction_score": score.traction_score,
                "uniqueness_score": score.uniqueness_score
            },
            feedback=["The investor felt this wasn't the right fit at this time."]
        )

        return RedirectResponse(url=f"{BASE_URL}/not-selected/{pitch_id}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/meeting-status/{pitch_id}")
def meeting_status(pitch_id: int, db: Session = Depends(get_db)):
    try:
        meeting = db.query(Meeting).filter(Meeting.pitch_id == pitch_id).first()
        if not meeting:
            return {"status": "no_meeting"}

        return {
            "status": meeting.status,
            "scheduled_time": meeting.scheduled_time,
            "deadline": meeting.deadline,
            "calendar_link": meeting.calendar_link
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    

