"""
scorer.py
Central scoring orchestrator.

Ties together:
  1. Resume structure extraction (LLM)
  2. Semantic similarity (sentence-transformers)
  3. Keyword match scoring
  4. Hybrid score computation
  5. LLM reasoning generation

Final Score = (0.6 × Semantic Score) + (0.4 × Keyword Score)  [both on 0–100 scale]
"""
import logging
from app.services.embeddings import compute_semantic_similarity
from app.services.keyword_scorer import compute_keyword_score
from app.services.llm_service import extract_resume_structure, generate_reasoning
from app.config import (
    SEMANTIC_WEIGHT, KEYWORD_WEIGHT,
    STRONG_THRESHOLD, MEDIUM_THRESHOLD,
)

logger = logging.getLogger(__name__)


def _category(score: float) -> str:
    if score >= STRONG_THRESHOLD:
        return "Strong Candidate"
    if score >= MEDIUM_THRESHOLD:
        return "Medium Candidate"
    return "Weak Candidate"


async def score_candidate(
    resume_text: str,
    jd_text: str,
    jd_parsed: dict,
    resume_filename: str = "",
) -> dict:
    """
    Run the full scoring pipeline for one candidate against a JD.

    Args:
        resume_text:     Cleaned resume text.
        jd_text:         Cleaned JD text.
        jd_parsed:       Structured JD dict (from extract_jd_structure).
        resume_filename: Original filename (for display purposes).

    Returns:
        A dict with all scored fields, ready to be stored as a Candidate row.
    """
    logger.info(f"Scoring: '{resume_filename}'")

    # ── Step 1: Parse resume structure ───────────────────────────────────
    resume_parsed = await extract_resume_structure(resume_text)

    # ── Step 2: Semantic similarity (0–100) ───────────────────────────────
    raw_sim = compute_semantic_similarity(resume_text, jd_text)
    semantic_score = round(raw_sim * 100.0, 2)

    # ── Step 3: Keyword match score (0–100) ───────────────────────────────
    kw = compute_keyword_score(
        resume_skills=resume_parsed.get("skills", []),
        jd_required_skills=jd_parsed.get("required_skills", []),
        jd_preferred_skills=jd_parsed.get("preferred_skills", []),
    )
    keyword_score = kw["keyword_score"]

    # ── Step 4: Hybrid final score ────────────────────────────────────────
    final_score = round(
        (SEMANTIC_WEIGHT * semantic_score) + (KEYWORD_WEIGHT * keyword_score),
        2,
    )
    final_score = float(min(max(final_score, 0.0), 100.0))
    category = _category(final_score)

    # ── Step 5: LLM reasoning ─────────────────────────────────────────────
    llm_reasoning = await generate_reasoning(
        resume_parsed=resume_parsed,
        jd_parsed=jd_parsed,
        final_score=final_score,
        skills_matched=kw["skills_matched"],
        skills_missing=kw["skills_missing"],
    )

    logger.info(
        f"'{resume_parsed.get('name')}' → "
        f"semantic={semantic_score:.1f}, keyword={keyword_score:.1f}, "
        f"final={final_score:.1f} [{category}]"
    )

    return {
        "name": resume_parsed.get("name", "Unknown Candidate"),
        "email": resume_parsed.get("email"),
        "phone": resume_parsed.get("phone"),
        "resume_text": resume_text,
        "extracted_skills": resume_parsed.get("skills", []),
        "years_experience": resume_parsed.get("years_experience"),
        "education": resume_parsed.get("education"),
        "current_role": resume_parsed.get("current_role"),
        "semantic_score": semantic_score,
        "keyword_score": keyword_score,
        "final_score": final_score,
        "skills_matched": kw["skills_matched"],
        "skills_missing": kw["skills_missing"],
        "category": category,
        "llm_reasoning": llm_reasoning,
        "resume_filename": resume_filename,
        "source_platform": "manual",
        "profile_url": None,
        "rank": 0,   # set by ranker.py after all candidates are scored
    }