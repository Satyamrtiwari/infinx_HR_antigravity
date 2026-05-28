"""
skills.py
Skill normalization and matching helpers.
Used by keyword_scorer.py to compare resume skills against JD skills.
"""


def normalize_skill(skill: str) -> str:
    """Convert skill to lowercase stripped form for comparison."""
    return skill.lower().strip()


def skills_match(resume_skill: str, jd_skill: str) -> bool:
    """
    Check whether a resume skill satisfies a JD skill requirement.

    Matching strategy (in order):
    1. Exact match (case-insensitive)
    2. JD skill is a substring of resume skill (e.g. "Python" in "Python 3")
    3. Resume skill is a substring of JD skill (e.g. "AWS" in "Amazon Web Services / AWS")

    Returns True if any condition matches.
    """
    r = normalize_skill(resume_skill)
    j = normalize_skill(jd_skill)

    if not r or not j:
        return False

    # Exact match
    if r == j:
        return True

    # Substring match — either direction
    if j in r or r in j:
        return True

    return False
