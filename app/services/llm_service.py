"""
llm_service.py
Async Groq API wrapper.

Responsibilities:
  - JD structured extraction  (job_title, required_skills, preferred_skills, …)
  - Resume structured extraction (name, email, skills, years_experience, …)
  - LLM reasoning generation (Strengths / Gaps / Verdict paragraph)

All functions are async and use AsyncGroq — never blocks the event loop.
"""
import json
import logging
from groq import AsyncGroq
from app.config import GROQ_API_KEY

logger = logging.getLogger(__name__)

_client: AsyncGroq | None = None
_MODEL = "llama-3.3-70b-versatile"


def _get_client() -> AsyncGroq:
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=GROQ_API_KEY)
    return _client


async def _call(
    messages: list[dict],
    temperature: float = 0.2,
    json_mode: bool = False,
    max_tokens: int = 1024,
) -> str:
    """Internal async Groq call. Returns the response text."""
    client = _get_client()
    kwargs: dict = {
        "model": _MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    response = await client.chat.completions.create(**kwargs)
    return response.choices[0].message.content


# ── JD Parser ─────────────────────────────────────────────────────────────────

async def extract_jd_structure(jd_text: str) -> dict:
    """
    Extract structured fields from a Job Description using the LLM.

    Returns dict with keys:
      job_title, required_skills, preferred_skills,
      min_years_experience, education_requirement, role_summary
    """
    excerpt = jd_text[:4000]

    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert HR analyst. Extract structured information "
                "from job descriptions. Return ONLY valid JSON. No markdown, "
                "no explanation — raw JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Job Description:\n\n{excerpt}\n\n"
                "Return a JSON object with exactly these keys:\n"
                "{\n"
                '  "job_title": "string",\n'
                '  "required_skills": ["skill1", "skill2"],\n'
                '  "preferred_skills": ["skill1"],\n'
                '  "min_years_experience": null or number,\n'
                '  "education_requirement": null or "string",\n'
                '  "role_summary": "2-3 sentence summary"\n'
                "}\n\n"
                "Rules:\n"
                "- Normalize skill names: 'k8s'→'Kubernetes', 'ML'→'Machine Learning', "
                "'JS'→'JavaScript', etc.\n"
                "- Be thorough — include ALL skills, explicit and implied.\n"
                "- Separate required from preferred/nice-to-have skills."
            ),
        },
    ]

    try:
        raw = await _call(messages, temperature=0.1, json_mode=True)
        result: dict = json.loads(raw)
        result.setdefault("job_title", "Unknown Role")
        result.setdefault("required_skills", [])
        result.setdefault("preferred_skills", [])
        result.setdefault("min_years_experience", None)
        result.setdefault("education_requirement", None)
        result.setdefault("role_summary", "")
        logger.info(
            f"JD parsed: role='{result['job_title']}', "
            f"required={len(result['required_skills'])}, "
            f"preferred={len(result['preferred_skills'])}"
        )
        return result

    except (json.JSONDecodeError, Exception) as e:
        logger.error(f"JD parsing failed: {e}")
        return {
            "job_title": "Unknown Role",
            "required_skills": [],
            "preferred_skills": [],
            "min_years_experience": None,
            "education_requirement": None,
            "role_summary": "",
        }


# ── Resume Parser ─────────────────────────────────────────────────────────────

async def extract_resume_structure(resume_text: str) -> dict:
    """
    Extract structured fields from a resume using the LLM.

    Returns dict with keys:
      name, email, phone, skills, years_experience,
      education, current_role, companies
    """
    excerpt = resume_text[:4000]

    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert HR analyst. Extract structured information "
                "from resumes. Return ONLY valid JSON. No markdown, no explanation."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Resume:\n\n{excerpt}\n\n"
                "Return a JSON object with exactly these keys:\n"
                "{\n"
                '  "name": "string",\n'
                '  "email": null or "string",\n'
                '  "phone": null or "string",\n'
                '  "skills": ["skill1", "skill2"],\n'
                '  "years_experience": null or number,\n'
                '  "education": null or "degree at institution",\n'
                '  "current_role": null or "string",\n'
                '  "companies": ["company1", "company2"]\n'
                "}\n\n"
                "Rules:\n"
                "- Normalize skill names consistently.\n"
                "- Extract ALL skills — technical, tools, domain, and soft skills.\n"
                "- years_experience: total professional work experience in years (number).\n"
                "- If a field cannot be determined, use null."
            ),
        },
    ]

    try:
        raw = await _call(messages, temperature=0.1, json_mode=True)
        result: dict = json.loads(raw)
        result.setdefault("name", "Unknown Candidate")
        result.setdefault("email", None)
        result.setdefault("phone", None)
        result.setdefault("skills", [])
        result.setdefault("years_experience", None)
        result.setdefault("education", None)
        result.setdefault("current_role", None)
        result.setdefault("companies", [])
        logger.info(
            f"Resume parsed: name='{result['name']}', "
            f"skills={len(result['skills'])}, "
            f"exp={result['years_experience']} yrs"
        )
        return result

    except (json.JSONDecodeError, Exception) as e:
        logger.error(f"Resume parsing failed: {e}")
        return {
            "name": "Unknown Candidate",
            "email": None,
            "phone": None,
            "skills": [],
            "years_experience": None,
            "education": None,
            "current_role": None,
            "companies": [],
        }


# ── Reasoning Generator ───────────────────────────────────────────────────────

async def generate_reasoning(
    resume_parsed: dict,
    jd_parsed: dict,
    final_score: float,
    skills_matched: list[str],
    skills_missing: list[str],
) -> str:
    """
    Generate an HR-style reasoning paragraph explaining the candidate's score.

    Returns a formatted string with Strengths, Gaps, and Verdict sections.
    Falls back to a plain message on API failure.
    """
    matched_str = ", ".join(skills_matched[:12]) if skills_matched else "None identified"
    missing_str = ", ".join(skills_missing[:12]) if skills_missing else "None identified"

    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert HR hiring assistant at Infinx. "
                "Write concise, professional, and honest candidate assessments."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Candidate: {resume_parsed.get('name', 'Unknown')}\n"
                f"Current Role: {resume_parsed.get('current_role', 'Not specified')}\n"
                f"Experience: {resume_parsed.get('years_experience', 'Unknown')} years\n"
                f"Education: {resume_parsed.get('education', 'Not specified')}\n\n"
                f"Applying for: {jd_parsed.get('job_title', 'Unknown Role')}\n"
                f"Required Skills: {', '.join(jd_parsed.get('required_skills', [])[:15])}\n\n"
                f"AI Match Score: {final_score:.1f}/100\n"
                f"Skills Matched ✅: {matched_str}\n"
                f"Skills Missing ❌: {missing_str}\n\n"
                "Write a 3-part assessment in exactly this format (max 100 words total):\n"
                "**Strengths:** [what makes this candidate suitable]\n"
                "**Gaps:** [key missing skills or experience]\n"
                "**Verdict:** [one sentence explaining the match score]"
            ),
        },
    ]

    try:
        return await _call(messages, temperature=0.2, max_tokens=220)
    except Exception as e:
        logger.error(f"LLM reasoning generation failed: {e}")
        return "Analysis not available due to a temporary error. Please retry."