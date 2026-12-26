from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

# Database connection
engine = create_engine(os.getenv("DATABASE_URL"))
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# ===== 1. FOUNDERS =====
class Founder(Base):
    __tablename__ = "founders"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    email = Column(String, unique=True)
    company_name = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship
    pitches = relationship("Pitch", back_populates="founder")


# ===== 2. INVESTORS =====
class Investor(Base):
    __tablename__ = "investors"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    email = Column(String, unique=True)
    thesis = Column(Text)
    sectors = Column(String)
    calendar_id = Column(String)

    # Relationships
    meetings = relationship("Meeting", back_populates="investor")


# ===== 3. PITCHES =====
class Pitch(Base):
    __tablename__ = "pitches"

    id = Column(Integer, primary_key=True)
    founder_id = Column(Integer, ForeignKey("founders.id"))
    investor_id = Column(Integer, ForeignKey("investors.id"))
    pitch_text = Column(Text)
    audio_url = Column(String)
    status = Column(String, default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    founder = relationship("Founder", back_populates="pitches")
    conversation_logs = relationship("ConversationLog", back_populates="pitch")
    research_results = relationship("ResearchResult", back_populates="pitch")
    rag_references = relationship("RagReference", back_populates="pitch")
    score = relationship("Score", back_populates="pitch", uselist=False)
    counterfactual = relationship("CounterfactualAnalysis", back_populates="pitch", uselist=False)
    meeting = relationship("Meeting", back_populates="pitch", uselist=False)


# ===== 4. CONVERSATION LOGS =====
class ConversationLog(Base):
    __tablename__ = "conversation_logs"

    id = Column(Integer, primary_key=True)
    pitch_id = Column(Integer, ForeignKey("pitches.id"))
    question = Column(Text)
    answer = Column(Text)
    turn_number = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

    pitch = relationship("Pitch", back_populates="conversation_logs")


# ===== 5. RESEARCH RESULTS =====
class ResearchResult(Base):
    __tablename__ = "research_results"

    id = Column(Integer, primary_key=True)
    pitch_id = Column(Integer, ForeignKey("pitches.id"))
    claim_checked = Column(Text)
    verified = Column(Boolean)
    source_url = Column(String)
    summary = Column(Text)

    pitch = relationship("Pitch", back_populates="research_results")


# ===== 6. RAG REFERENCES =====
class RagReference(Base):
    __tablename__ = "rag_references"

    id = Column(Integer, primary_key=True)
    pitch_id = Column(Integer, ForeignKey("pitches.id"))
    similar_pitch_id = Column(Integer)
    similarity_score = Column(Float)
    chroma_doc_id = Column(String)

    pitch = relationship("Pitch", back_populates="rag_references")


# ===== 7. SCORES =====
class Score(Base):
    __tablename__ = "scores"

    id = Column(Integer, primary_key=True)
    pitch_id = Column(Integer, ForeignKey("pitches.id"))
    market_score = Column(Float)
    team_score = Column(Float)
    traction_score = Column(Float)
    uniqueness_score = Column(Float)
    final_score = Column(Float)
    reasoning = Column(Text)

    pitch = relationship("Pitch", back_populates="score")


# ===== 8. COUNTERFACTUAL ANALYSIS =====
class CounterfactualAnalysis(Base):
    __tablename__ = "counterfactual_analysis"

    id = Column(Integer, primary_key=True)
    pitch_id = Column(Integer, ForeignKey("pitches.id"))
    pro_case = Column(Text)
    con_case = Column(Text)
    final_verdict = Column(Text)

    pitch = relationship("Pitch", back_populates="counterfactual")


# ===== 9. MEETINGS =====
class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True)
    pitch_id = Column(Integer, ForeignKey("pitches.id"))
    investor_id = Column(Integer, ForeignKey("investors.id"))
    status = Column(String, default="pending")
    scheduled_time = Column(DateTime)
    calendar_link = Column(String)
    deadline = Column(DateTime)

    pitch = relationship("Pitch", back_populates="meeting")
    investor = relationship("Investor", back_populates="meetings")


# ===== CREATE ALL TABLES =====
def init_db():
    Base.metadata.create_all(engine)
    print("All tables created successfully!")


if __name__ == "__main__":
    init_db()