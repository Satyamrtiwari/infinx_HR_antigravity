"""
schemas.py
Pydantic v2 request/response models.
Used for OpenAPI documentation, response validation, and serialization.
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ── Candidate ─────────────────────────────────────────────────────────────────

class CandidateResult(BaseModel):
    id: int
    name: str
    email: Optional[str]
    phone: Optional[str]
    final_score: float
    semantic_score: float
    keyword_score: float
    category: str
    skills_matched: list[str]
    skills_missing: list[str]
    extracted_skills: list[str]
    years_experience: Optional[float]
    education: Optional[str]
    current_role: Optional[str]
    llm_reasoning: str
    rank: int
    resume_filename: str
    source_platform: str

    model_config = {"from_attributes": True}


# ── Analysis Job ──────────────────────────────────────────────────────────────

class AnalysisJobResponse(BaseModel):
    job_id: int
    job_title: str
    status: str
    total_candidates: int
    candidates: list[CandidateResult]
    created_at: datetime

    model_config = {"from_attributes": True}


class JobListItem(BaseModel):
    id: int
    job_title: str
    status: str
    total_candidates: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Errors ────────────────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    error: str
    detail: str
