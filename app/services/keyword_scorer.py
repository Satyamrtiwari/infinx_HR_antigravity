"""
keyword_scorer.py
Scores how well a candidate's skills match the JD's required and preferred skills.

Algorithm:
  - Required skills carry 70% weight (hard requirements)
  - Preferred skills carry 30% weight (nice-to-have)
  - Matching uses case-insensitive substring comparison via skills.skills_match()

Returns keyword_score (0–100), skills_matched list, and skills_missing list.
"""
import logging
from app.utils.skills import skills_match

logger = logging.getLogger(__name__)


def compute_keyword_score(
    resume_skills: list[str],
    jd_required_skills: list[str],
    jd_preferred_skills: list[str],
) -> dict:
    """
    Compare resume skills against JD required and preferred skills.

    Args:
        resume_skills:       Skills extracted from the candidate's resume.
        jd_required_skills:  Must-have skills from the JD.
        jd_preferred_skills: Nice-to-have skills from the JD.

    Returns:
        {
            "keyword_score":  float (0–100),
            "skills_matched": list[str],
            "skills_missing": list[str],
        }
    """
    matched: list[str] = []
    missing_required: list[str] = []
    missing_preferred: list[str] = []

    # ── Score required skills (weight = 70%) ──────────────────────────────
    for jd_skill in jd_required_skills:
        found = any(skills_match(r, jd_skill) for r in resume_skills)
        if found:
            matched.append(jd_skill)
        else:
            missing_required.append(jd_skill)

    # ── Score preferred skills (weight = 30%) ─────────────────────────────
    for jd_skill in jd_preferred_skills:
        found = any(skills_match(r, jd_skill) for r in resume_skills)
        if found:
            matched.append(jd_skill)
        else:
            missing_preferred.append(jd_skill)

    # ── Sub-scores ────────────────────────────────────────────────────────
    if jd_required_skills:
        req_matched = len(jd_required_skills) - len(missing_required)
        required_score = (req_matched / len(jd_required_skills)) * 100.0
    else:
        required_score = 100.0   # no requirements = full score

    if jd_preferred_skills:
        pref_matched = len(jd_preferred_skills) - len(missing_preferred)
        preferred_score = (pref_matched / len(jd_preferred_skills)) * 100.0
    else:
        preferred_score = 100.0

    # ── Weighted combination ──────────────────────────────────────────────
    keyword_score = round((0.7 * required_score) + (0.3 * preferred_score), 2)
    keyword_score = float(min(max(keyword_score, 0.0), 100.0))

    # Combine missing lists — required first, then top preferred gaps
    skills_missing = missing_required + missing_preferred[:5]

    logger.info(
        f"Keyword score: {keyword_score:.1f} | "
        f"Required: {len(jd_required_skills)-len(missing_required)}/{len(jd_required_skills)} | "
        f"Preferred: {len(jd_preferred_skills)-len(missing_preferred)}/{len(jd_preferred_skills)}"
    )

    return {
        "keyword_score": keyword_score,
        "skills_matched": list(dict.fromkeys(matched)),    # deduplicated, order preserved
        "skills_missing": list(dict.fromkeys(skills_missing)),
    }
