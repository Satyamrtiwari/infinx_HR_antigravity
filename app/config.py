import os
import logging
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ── API Keys ──────────────────────────────────────────────
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")

# ── Database ──────────────────────────────────────────────
DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "sqlite+aiosqlite:///./resume_analyzer.db"
)

# ── File Upload Limits ────────────────────────────────────
MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "10"))
MAX_FILE_SIZE_BYTES: int = MAX_FILE_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSIONS: set[str] = {".pdf", ".docx", ".txt"}

# ── Scoring Weights ───────────────────────────────────────
# Final Score = (SEMANTIC_WEIGHT × semantic) + (KEYWORD_WEIGHT × keyword)
SEMANTIC_WEIGHT: float = 0.6
KEYWORD_WEIGHT: float = 0.4

# Within keyword score: required skills weighted heavier than preferred
REQUIRED_SKILL_WEIGHT: float = 0.7
PREFERRED_SKILL_WEIGHT: float = 0.3

# ── Score Thresholds ──────────────────────────────────────
STRONG_THRESHOLD: float = 75.0
MEDIUM_THRESHOLD: float = 50.0


def validate_config() -> None:
    """
    Validate all required environment variables on startup.
    Raises RuntimeError immediately if anything critical is missing.
    """
    errors = []

    if not GROQ_API_KEY:
        errors.append(
            "GROQ_API_KEY is missing or empty. "
            "Add it to your .env file: GROQ_API_KEY=your_key_here"
        )

    if errors:
        for err in errors:
            logger.critical(f"CONFIG ERROR: {err}")
        raise RuntimeError(
            "Application cannot start due to missing configuration:\n"
            + "\n".join(f"  • {e}" for e in errors)
        )

    logger.info("Configuration validated successfully.")