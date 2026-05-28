"""
routes/analyzer.py
POST /api/v1/analyze

Accepts one JD file + one or more resume files.
Returns ranked candidates scored 0–100.
"""
import asyncio
import logging
from typing import List

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.db_models import AnalysisJob, Candidate
from app.models.schemas import AnalysisJobResponse, CandidateResult
from app.services.extractor import extract_text
from app.services.llm_service import extract_jd_structure
from app.services.scorer import score_candidate
from app.services.ranker import rank_candidates
from app.utils.file_validator import validate_upload

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Analysis"])


@router.post(
    "/analyze",
    response_model=AnalysisJobResponse,
    summary="Analyze resumes against a job description",
    description=(
        "Upload one Job Description (PDF/DOCX) and one or more candidate resumes. "
        "Returns all candidates ranked by AI-computed match score (0–100)."
    ),
)
async def analyze(
    jd: UploadFile = File(..., description="Job Description — PDF or DOCX"),
    resumes: List[UploadFile] = File(..., description="Resume files — PDF or DOCX (multiple allowed)"),
    db: AsyncSession = Depends(get_db),
) -> AnalysisJobResponse:

    if not resumes:
        raise HTTPException(status_code=400, detail="At least one resume file is required.")

    # ── 1. Validate all uploaded files ────────────────────────────────────
    await validate_upload(jd)
    for resume in resumes:
        await validate_upload(resume)

    # ── 2. Extract JD text ────────────────────────────────────────────────
    try:
        jd_text = await extract_text(jd)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # ── 3. Parse JD structure (LLM) ───────────────────────────────────────
    jd_parsed = await extract_jd_structure(jd_text)

    # ── 4. Create AnalysisJob record (status=processing) ──────────────────
    job = AnalysisJob(
        job_title=jd_parsed.get("job_title", "Unknown Role"),
        jd_text=jd_text,
        jd_required_skills=jd_parsed.get("required_skills", []),
        jd_preferred_skills=jd_parsed.get("preferred_skills", []),
        jd_min_experience=jd_parsed.get("min_years_experience"),
        status="processing",
        source="manual_upload",
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    job_id = job.id
    logger.info(f"Job {job_id} created: '{job.job_title}', {len(resumes)} resume(s)")

    try:
        # ── 5. Extract resume texts concurrently ──────────────────────────
        async def _extract(upload: UploadFile) -> tuple[str, str]:
            try:
                text = await extract_text(upload)
                return text, upload.filename or "unknown"
            except ValueError as e:
                logger.warning(f"Skipping '{upload.filename}': {e}")
                return "", upload.filename or "unknown"

        extracted = await asyncio.gather(*[_extract(r) for r in resumes])
        valid = [(txt, fn) for txt, fn in extracted if txt.strip()]

        if not valid:
            raise HTTPException(
                status_code=400,
                detail=(
                    "None of the uploaded resume files could be read. "
                    "Please check that they are valid PDF or DOCX files."
                ),
            )

        # ── 6. Score all candidates concurrently ──────────────────────────
        scored = await asyncio.gather(
            *[
                score_candidate(txt, jd_text, jd_parsed, fn)
                for txt, fn in valid
            ]
        )

        # ── 7. Rank candidates ────────────────────────────────────────────
        ranked = rank_candidates(list(scored))

        # ── 8. Persist candidates to DB ───────────────────────────────────
        db_candidates: list[Candidate] = []
        for c in ranked:
            row = Candidate(
                job_id=job_id,
                name=c["name"],
                email=c.get("email"),
                phone=c.get("phone"),
                resume_text=c["resume_text"],
                extracted_skills=c.get("extracted_skills", []),
                years_experience=c.get("years_experience"),
                education=c.get("education"),
                current_role=c.get("current_role"),
                semantic_score=c["semantic_score"],
                keyword_score=c["keyword_score"],
                final_score=c["final_score"],
                skills_matched=c.get("skills_matched", []),
                skills_missing=c.get("skills_missing", []),
                category=c["category"],
                llm_reasoning=c["llm_reasoning"],
                rank=c["rank"],
                resume_filename=c["resume_filename"],
                source_platform=c.get("source_platform", "manual"),
                profile_url=c.get("profile_url"),
            )
            db.add(row)
            db_candidates.append(row)

        job.status = "completed"
        await db.commit()

        for row in db_candidates:
            await db.refresh(row)

        logger.info(f"Job {job_id} completed — {len(ranked)} candidates ranked.")

        # ── 9. Build response ─────────────────────────────────────────────
        results = [
            CandidateResult(
                id=row.id,
                name=row.name,
                email=row.email,
                phone=row.phone,
                final_score=row.final_score,
                semantic_score=row.semantic_score,
                keyword_score=row.keyword_score,
                category=row.category,
                skills_matched=row.skills_matched or [],
                skills_missing=row.skills_missing or [],
                extracted_skills=row.extracted_skills or [],
                years_experience=row.years_experience,
                education=row.education,
                current_role=row.current_role,
                llm_reasoning=row.llm_reasoning,
                rank=row.rank,
                resume_filename=row.resume_filename,
                source_platform=row.source_platform,
            )
            for row in db_candidates
        ]

        return AnalysisJobResponse(
            job_id=job_id,
            job_title=jd_parsed.get("job_title", "Unknown Role"),
            status="completed",
            total_candidates=len(results),
            candidates=results,
            created_at=job.created_at,
        )

    except HTTPException:
        job.status = "failed"
        await db.commit()
        raise

    except Exception as e:
        logger.exception(f"Job {job_id} failed with unexpected error: {e}")
        job.status = "failed"
        await db.commit()
        raise HTTPException(
            status_code=500,
            detail="An internal error occurred while processing your request. Please try again.",
        )