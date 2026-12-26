"""All ORM models. Import from here so Alembic sees every table."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, EmbeddingVector, utcnow


# ---------------------------------------------------------------- enums (as str)
class Role:
    FOUNDER = "founder"
    INVESTOR = "investor"
    ADMIN = "admin"
    ALL = (FOUNDER, INVESTOR, ADMIN)


class PitchStatus:
    SUBMITTED = "submitted"          # queued for processing
    VALIDATING = "validating"
    INVALID = "invalid"              # spam / gibberish / irrelevant
    ANALYZING = "analyzing"
    INTERVIEW = "interview"          # waiting for founder answers
    EVALUATING = "evaluating"        # research + scoring running
    QUALIFIED = "qualified"
    NEEDS_IMPROVEMENT = "needs_improvement"
    FAILED = "failed"                # processing error (retryable)
    SUPERSEDED = "superseded"        # a newer version was submitted
    PROCESSING = (SUBMITTED, VALIDATING, ANALYZING, EVALUATING)


class MatchStatus:
    FORWARDED = "forwarded"
    VIEWED = "viewed"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    MEETING_SCHEDULED = "meeting_scheduled"
    NO_RESPONSE = "no_response"
    AWAITING = (FORWARDED, VIEWED)       # 24h timer is running
    RESPONDED = (ACCEPTED, DECLINED, MEETING_SCHEDULED)


class EvidenceStatus:
    VERIFIED = "verified"
    PARTIAL = "partially_supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTED = "contradicted"
    UNVERIFIABLE = "unverifiable"
    ALL = (VERIFIED, PARTIAL, UNSUPPORTED, CONTRADICTED, UNVERIFIABLE)


# ---------------------------------------------------------------- users
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20), index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[Optional[str]] = mapped_column(String(40))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_login_at: Mapped[Optional[datetime]]

    founder_profile: Mapped[Optional["FounderProfile"]] = relationship(back_populates="user", uselist=False)
    investor_profile: Mapped[Optional["InvestorProfile"]] = relationship(back_populates="user", uselist=False)


class FounderProfile(Base):
    __tablename__ = "founder_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(500))
    bio: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    user: Mapped[User] = relationship(back_populates="founder_profile")


class InvestorProfile(Base):
    __tablename__ = "investor_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    firm_name: Mapped[Optional[str]] = mapped_column(String(200))
    title: Mapped[Optional[str]] = mapped_column(String(200))
    sectors: Mapped[list] = mapped_column(JSON, default=list)       # ["fintech", "saas"]
    stages: Mapped[list] = mapped_column(JSON, default=list)        # ["pre-seed", "seed"]
    geographies: Mapped[list] = mapped_column(JSON, default=list)
    check_size_min: Mapped[Optional[float]] = mapped_column(Float)  # USD
    check_size_max: Mapped[Optional[float]] = mapped_column(Float)
    thesis: Mapped[Optional[str]] = mapped_column(Text)
    thesis_embedding = mapped_column(EmbeddingVector(), nullable=True)
    accepting_pitches: Mapped[bool] = mapped_column(Boolean, default=True)
    max_pitches_per_week: Mapped[int] = mapped_column(Integer, default=20)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="investor_profile")


class Startup(Base):
    __tablename__ = "startups"

    id: Mapped[int] = mapped_column(primary_key=True)
    founder_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    industry: Mapped[str] = mapped_column(String(100))
    website: Mapped[Optional[str]] = mapped_column(String(500))
    stage: Mapped[str] = mapped_column(String(40))
    country: Mapped[Optional[str]] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    founder: Mapped[User] = relationship()
    pitches: Mapped[list["PitchSubmission"]] = relationship(back_populates="startup", order_by="PitchSubmission.version")


# ---------------------------------------------------------------- pitches
class PitchSubmission(Base):
    __tablename__ = "pitch_submissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    startup_id: Mapped[int] = mapped_column(ForeignKey("startups.id", ondelete="CASCADE"), index=True)
    founder_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    previous_version_id: Mapped[Optional[int]] = mapped_column(ForeignKey("pitch_submissions.id"))
    status: Mapped[str] = mapped_column(String(30), default=PitchStatus.SUBMITTED, index=True)
    status_detail: Mapped[Optional[str]] = mapped_column(String(300))

    pitch_text: Mapped[Optional[str]] = mapped_column(Text)        # written by founder
    extracted_text: Mapped[Optional[str]] = mapped_column(Text)    # from uploaded docs
    funding_ask: Mapped[Optional[str]] = mapped_column(String(200))
    consent_to_learning: Mapped[bool] = mapped_column(Boolean, default=False)

    validation: Mapped[Optional[dict]] = mapped_column(JSON)
    analysis: Mapped[Optional[dict]] = mapped_column(JSON)
    anonymized_summary: Mapped[Optional[str]] = mapped_column(Text)
    final_score: Mapped[Optional[float]] = mapped_column(Float)
    error_message: Mapped[Optional[str]] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    interview_completed_at: Mapped[Optional[datetime]]
    evaluated_at: Mapped[Optional[datetime]]

    startup: Mapped[Startup] = relationship(back_populates="pitches")
    founder: Mapped[User] = relationship(foreign_keys=[founder_id])
    documents: Mapped[list["UploadedDocument"]] = relationship(back_populates="pitch", cascade="all, delete-orphan")
    questions: Mapped[list["InterviewQuestion"]] = relationship(
        back_populates="pitch", cascade="all, delete-orphan", order_by="InterviewQuestion.order_index"
    )
    findings: Mapped[list["ResearchFinding"]] = relationship(back_populates="pitch", cascade="all, delete-orphan")
    report: Mapped[Optional["EvaluationReport"]] = relationship(back_populates="pitch", uselist=False, cascade="all, delete-orphan")
    embedding: Mapped[Optional["PitchEmbedding"]] = relationship(back_populates="pitch", uselist=False, cascade="all, delete-orphan")
    similar_matches: Mapped[list["SimilarityMatch"]] = relationship(
        foreign_keys="SimilarityMatch.pitch_id", back_populates="pitch", cascade="all, delete-orphan"
    )
    investor_matches: Mapped[list["InvestorPitchMatch"]] = relationship(back_populates="pitch", cascade="all, delete-orphan")

    @property
    def full_text(self) -> str:
        parts = [p for p in (self.pitch_text, self.extracted_text) if p and p.strip()]
        return "\n\n".join(parts)


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), index=True)
    original_filename: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[Optional[str]] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_path: Mapped[str] = mapped_column(String(500))
    extracted_chars: Mapped[int] = mapped_column(Integer, default=0)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text)
    # AI reading of picture-only pages; NULL when the text layer was enough. See services/slide_reader.py.
    # {"status": "pending|done|partial|failed", "label": "Page", "keys": [..], "text": {key: str}, "missed": [..], "skipped": [..]}
    ocr: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    pitch: Mapped[PitchSubmission] = relationship(back_populates="documents")


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), index=True)
    order_index: Mapped[int] = mapped_column(Integer)
    question: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(60))
    rationale: Mapped[Optional[str]] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="initial")  # initial | followup | similarity
    parent_question_id: Mapped[Optional[int]] = mapped_column(ForeignKey("interview_questions.id"))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | answered | skipped
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    pitch: Mapped[PitchSubmission] = relationship(back_populates="questions")
    answer: Mapped[Optional["FounderAnswer"]] = relationship(back_populates="question", uselist=False, cascade="all, delete-orphan")


class FounderAnswer(Base):
    __tablename__ = "founder_answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("interview_questions.id", ondelete="CASCADE"), unique=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), index=True)
    answer: Mapped[str] = mapped_column(Text)
    assessment: Mapped[str] = mapped_column(String(30), default="not_assessed")  # sufficient|unclear|evasive|contradictory|not_assessed
    assessment_notes: Mapped[Optional[str]] = mapped_column(Text)
    contradiction: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    question: Mapped[InterviewQuestion] = relationship(back_populates="answer")


class ResearchFinding(Base):
    __tablename__ = "research_findings"

    id: Mapped[int] = mapped_column(primary_key=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="claim")  # claim | competitor
    claim: Mapped[str] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(30))  # EvidenceStatus
    explanation: Mapped[Optional[str]] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSON, default=list)  # [{title,url,snippet}]
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    pitch: Mapped[PitchSubmission] = relationship(back_populates="findings")


class EvaluationReport(Base):
    __tablename__ = "evaluation_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), unique=True)
    overall_score: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    decision: Mapped[str] = mapped_column(String(30))  # qualified | needs_improvement
    summary: Mapped[str] = mapped_column(Text)
    score_explanation: Mapped[Optional[str]] = mapped_column(Text)
    strengths: Mapped[list] = mapped_column(JSON, default=list)
    weaknesses: Mapped[list] = mapped_column(JSON, default=list)
    missing_information: Mapped[list] = mapped_column(JSON, default=list)
    risk_factors: Mapped[list] = mapped_column(JSON, default=list)
    unsupported_claims: Mapped[list] = mapped_column(JSON, default=list)
    recommendations: Mapped[list] = mapped_column(JSON, default=list)
    investor_summary: Mapped[Optional[dict]] = mapped_column(JSON)
    model_name: Mapped[Optional[str]] = mapped_column(String(80))
    prompt_version: Mapped[Optional[str]] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    pitch: Mapped[PitchSubmission] = relationship(back_populates="report")
    category_scores: Mapped[list["CategoryScore"]] = relationship(back_populates="report", cascade="all, delete-orphan")


class CategoryScore(Base):
    __tablename__ = "category_scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("evaluation_reports.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(60))
    label: Mapped[str] = mapped_column(String(100))
    weight: Mapped[float] = mapped_column(Float)
    score: Mapped[float] = mapped_column(Float)  # 0..10
    reasoning: Mapped[str] = mapped_column(Text)
    evidence_status: Mapped[str] = mapped_column(String(20))  # strong | limited | missing | negative

    report: Mapped[EvaluationReport] = relationship(back_populates="category_scores")


# ---------------------------------------------------------------- similarity / learning
class PitchEmbedding(Base):
    __tablename__ = "pitch_embeddings"

    id: Mapped[int] = mapped_column(primary_key=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), unique=True)
    embedding = mapped_column(EmbeddingVector())
    industry: Mapped[Optional[str]] = mapped_column(String(100))
    summary_anonymized: Mapped[str] = mapped_column(Text)
    facets: Mapped[Optional[dict]] = mapped_column(JSON)  # core idea, problem, solution, audience, model...
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    pitch: Mapped[PitchSubmission] = relationship(back_populates="embedding")


class SimilarityMatch(Base):
    __tablename__ = "similarity_matches"
    __table_args__ = (UniqueConstraint("pitch_id", "similar_pitch_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), index=True)
    similar_pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"))
    similarity_score: Mapped[float] = mapped_column(Float)  # 0..100
    band: Mapped[str] = mapped_column(String(20))  # low | moderate | high | very_high
    classification: Mapped[Optional[str]] = mapped_column(String(40))
    comparison: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    pitch: Mapped[PitchSubmission] = relationship(foreign_keys=[pitch_id], back_populates="similar_matches")
    similar_pitch: Mapped[PitchSubmission] = relationship(foreign_keys=[similar_pitch_id])


# ---------------------------------------------------------------- investor workflow
class InvestorPitchMatch(Base):
    """A qualified pitch forwarded to one investor. Holds the 24h response timer."""

    __tablename__ = "investor_pitch_matches"
    __table_args__ = (
        UniqueConstraint("pitch_id", "investor_id"),
        Index("ix_match_timer", "status", "response_deadline"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), index=True)
    investor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    match_score: Mapped[float] = mapped_column(Float)
    match_reasons: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(30), default=MatchStatus.FORWARDED)
    forwarded_at: Mapped[datetime] = mapped_column(default=utcnow)
    viewed_at: Mapped[Optional[datetime]]
    response_deadline: Mapped[datetime]
    responded_at: Mapped[Optional[datetime]]
    decline_reason: Mapped[Optional[str]] = mapped_column(Text)
    timeout_notified_at: Mapped[Optional[datetime]]

    pitch: Mapped[PitchSubmission] = relationship(back_populates="investor_matches")
    investor: Mapped[User] = relationship()
    decisions: Mapped[list["InvestorDecision"]] = relationship(back_populates="match", cascade="all, delete-orphan")
    meetings: Mapped[list["Meeting"]] = relationship(back_populates="match", cascade="all, delete-orphan")


class InvestorDecision(Base):
    __tablename__ = "investor_decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("investor_pitch_matches.id", ondelete="CASCADE"), index=True)
    investor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    decision: Mapped[str] = mapped_column(String(20))  # accept | decline | schedule
    note: Mapped[Optional[str]] = mapped_column(Text)
    ai_feedback_rating: Mapped[Optional[int]] = mapped_column(Integer)  # 1-5: was the AI assessment useful/accurate?
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    match: Mapped[InvestorPitchMatch] = relationship(back_populates="decisions")


class Meeting(Base):
    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("investor_pitch_matches.id", ondelete="CASCADE"), index=True)
    pitch_id: Mapped[int] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="CASCADE"), index=True)
    investor_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    founder_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scheduled_start: Mapped[datetime]
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30)
    timezone: Mapped[str] = mapped_column(String(60), default="UTC")
    meeting_url: Mapped[str] = mapped_column(String(500))
    provider: Mapped[str] = mapped_column(String(30))
    external_event_id: Mapped[Optional[str]] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="scheduled")  # scheduled | cancelled | completed
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    match: Mapped[InvestorPitchMatch] = relationship(back_populates="meetings")
    investor: Mapped[User] = relationship(foreign_keys=[investor_id])
    founder: Mapped[User] = relationship(foreign_keys=[founder_id])
    pitch: Mapped[PitchSubmission] = relationship()


# ---------------------------------------------------------------- ops
class EmailLog(Base):
    __tablename__ = "email_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    to_email: Mapped[str] = mapped_column(String(320), index=True)
    subject: Mapped[str] = mapped_column(String(500))
    template: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20))  # sent | failed | logged (console provider)
    provider: Mapped[str] = mapped_column(String(20))
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(200))
    error: Mapped[Optional[str]] = mapped_column(Text)
    dedupe_key: Mapped[Optional[str]] = mapped_column(String(200), unique=True)
    pitch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("pitch_submissions.id", ondelete="SET NULL"), index=True)
    match_id: Mapped[Optional[int]] = mapped_column(ForeignKey("investor_pitch_matches.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Job(Base):
    """Durable background job queue (Postgres SKIP LOCKED)."""

    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_poll", "status", "run_after"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued | running | done | failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    run_after: Mapped[datetime] = mapped_column(default=utcnow)
    locked_at: Mapped[Optional[datetime]]
    locked_by: Mapped[Optional[str]] = mapped_column(String(100))
    last_error: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    finished_at: Mapped[Optional[datetime]]


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[Optional[str]] = mapped_column(String(60))
    entity_id: Mapped[Optional[int]] = mapped_column(Integer)
    details: Mapped[Optional[dict]] = mapped_column(JSON)
    ip: Mapped[Optional[str]] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)


class AppSetting(Base):
    """Runtime-configurable settings (threshold, similarity bands) editable by admins."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
