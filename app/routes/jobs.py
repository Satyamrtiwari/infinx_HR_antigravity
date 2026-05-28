"""
routes/jobs.py
Job management endpoints:
  GET    /api/v1/jobs            → list all past analysis jobs
  GET    /api/v1/jobs/{job_id}   → get one job with all candidates
  GET    /api/v1/candidates/{id} → get one candidate detail
  DELETE /api/v1/jobs/{job_id}   → delete job + all its candidates
"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.db_models import AnalysisJob, Candidate
from app.models.schemas import AnalysisJobResponse, JobListItem, CandidateResult

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Jobs"])


@router.get(
    "/jobs",
    response_model=list[JobListItem],
    summary="List all analysis jobs",
)
async def list_jobs(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(
            AnalysisJob.id,
            AnalysisJob.job_title,
            AnalysisJob.status,
            AnalysisJob.created_at,
            func.count(Candidate.id).label("total_candidates"),
        )
        .outerjoin(Candidate, Candidate.job_id == AnalysisJob.id)
        .group_by(AnalysisJob.id)
        .order_by(AnalysisJob.created_at.desc())
    )
    rows = result.all()
    return [
        JobListItem(
            id=row.id,
            job_title=row.job_title,
            status=row.status,
            total_candidates=row.total_candidates or 0,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get(
    "/jobs/{job_id}",
    response_model=AnalysisJobResponse,
    summary="Get a job with all candidates",
)
async def get_job(job_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AnalysisJob)
        .options(selectinload(AnalysisJob.candidates))
        .where(AnalysisJob.id == job_id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")

    candidates = sorted(job.candidates, key=lambda c: c.rank)

    return AnalysisJobResponse(
        job_id=job.id,
        job_title=job.job_title,
        status=job.status,
        total_candidates=len(candidates),
        candidates=[_to_result(c) for c in candidates],
        created_at=job.created_at,
    )


@router.get(
    "/candidates/{candidate_id}",
    response_model=CandidateResult,
    summary="Get a single candidate detail",
)
async def get_candidate(candidate_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Candidate).where(Candidate.id == candidate_id)
    )
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail=f"Candidate {candidate_id} not found.")
    return _to_result(candidate)


@router.delete(
    "/jobs/{job_id}",
    summary="Delete a job and all its candidates",
)
async def delete_job(job_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AnalysisJob).where(AnalysisJob.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")

    await db.delete(job)
    await db.commit()
    logger.info(f"Deleted job {job_id}")
    return {"message": f"Job {job_id} and all its candidates have been deleted."}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _to_result(c: Candidate) -> CandidateResult:
    return CandidateResult(
        id=c.id,
        name=c.name,
        email=c.email,
        phone=c.phone,
        final_score=c.final_score,
        semantic_score=c.semantic_score,
        keyword_score=c.keyword_score,
        category=c.category,
        skills_matched=c.skills_matched or [],
        skills_missing=c.skills_missing or [],
        extracted_skills=c.extracted_skills or [],
        years_experience=c.years_experience,
        education=c.education,
        current_role=c.current_role,
        llm_reasoning=c.llm_reasoning,
        rank=c.rank,
        resume_filename=c.resume_filename,
        source_platform=c.source_platform,
    )
