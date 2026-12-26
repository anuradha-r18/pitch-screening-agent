from sqlalchemy.orm import sessionmaker
from models import engine, Founder, Investor, Pitch, ConversationLog, ResearchResult, RagReference, Score, CounterfactualAnalysis, Meeting
from datetime import datetime, timedelta

SessionLocal = sessionmaker(bind=engine)


def get_db():
    """Database session banata hai — har request ke liye alag session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def save_pitch_to_db(
    db,
    pitch_text,
    founder_name,
    founder_email,
    qa_pairs,
    research_results,
    similar_pitches,
    scores,
    decision,
    competitors
):
    """
    Poori pitch evaluation ka data ek baar mein database mein save karta hai.
    """

    # Step 1: Founder check karo — already hai ya naya banao
    founder = db.query(Founder).filter(Founder.email == founder_email).first()
    if not founder:
        founder = Founder(
            name=founder_name,
            email=founder_email,
        )
        db.add(founder)
        db.flush()  # ID generate ho jaye

    # Step 2: Pitch save karo
    pitch = Pitch(
        founder_id=founder.id,
        pitch_text=pitch_text,
        status=decision.lower(),
        created_at=datetime.utcnow()
    )
    db.add(pitch)
    db.flush()

    # Step 3: Conversation logs save karo (Q&A)
    for i, pair in enumerate(qa_pairs):
        log = ConversationLog(
            pitch_id=pitch.id,
            question=pair["question"],
            answer=pair["answer"],
            turn_number=i + 1,
            created_at=datetime.utcnow()
        )
        db.add(log)

    # Step 4: Research results save karo
    for result in research_results:
        research = ResearchResult(
            pitch_id=pitch.id,
            claim_checked=result["claim"],
            verified=result["status"] == "VERIFIED",
            summary=result["explanation"]
        )
        db.add(research)

    # Step 5: Score save karo
    score = Score(
        pitch_id=pitch.id,
        market_score=scores["market_score"],
        team_score=scores["team_score"],
        traction_score=scores["traction_score"],
        uniqueness_score=scores["uniqueness_score"],
        final_score=scores["final_score"],
        reasoning=scores["overall_reasoning"]
    )
    db.add(score)

    # Step 6: Meeting create karo agar ACCEPT hua
    if decision == "ACCEPT":
        meeting = Meeting(
            pitch_id=pitch.id,
            status="pending",
            deadline=datetime.utcnow() + timedelta(hours=48)
        )
        db.add(meeting)

    # Step 7: Sab kuch ek saath save karo
    db.commit()
    db.refresh(pitch)

    print(f"Pitch saved to database with ID: {pitch.id}")
    return pitch.id