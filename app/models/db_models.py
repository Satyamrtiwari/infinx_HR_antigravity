"""
db_models.py
SQLAlchemy ORM table definitions.

Tables:
  - AnalysisJob  : one JD analysis session (one JD vs N resumes)
  - Candidate    : one candidate scored within a job
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Integer, String, Float, Text, DateTime,
    ForeignKey, JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_title: Mapped[str] = mapped_column(String(255), default="Untitled Role")
    jd_text: Mapped[str] = mapped_column(Text, nullable=False)
    jd_required_skills: Mapped[list] = mapped_column(JSON, default=list)
    jd_preferred_skills: Mapped[list] = mapped_column(JSON, default=list)
    jd_min_experience: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="processing")
    source: Mapped[str] = mapped_column(String(50), default="manual_upload")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    candidates: Mapped[list["Candidate"]] = relationship(
        "Candidate",
        back_populates="job",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("analysis_jobs.id"), nullable=False
    )

    # Identity
    name: Mapped[str] = mapped_column(String(255), default="Unknown Candidate")
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Content
    resume_text: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_skills: Mapped[list] = mapped_column(JSON, default=list)
    years_experience: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    education: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    current_role: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Scores
    semantic_score: Mapped[float] = mapped_column(Float, default=0.0)
    keyword_score: Mapped[float] = mapped_column(Float, default=0.0)
    final_score: Mapped[float] = mapped_column(Float, default=0.0)

    # Skill gap analysis
    skills_matched: Mapped[list] = mapped_column(JSON, default=list)
    skills_missing: Mapped[list] = mapped_column(JSON, default=list)

    # Assessment
    category: Mapped[str] = mapped_column(String(50), default="Weak Candidate")
    llm_reasoning: Mapped[str] = mapped_column(Text, default="")

    # Ranking
    rank: Mapped[int] = mapped_column(Integer, default=0)

    # File metadata
    resume_filename: Mapped[str] = mapped_column(String(255), default="")
    source_platform: Mapped[str] = mapped_column(String(50), default="manual")
    profile_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    job: Mapped["AnalysisJob"] = relationship("AnalysisJob", back_populates="candidates")
