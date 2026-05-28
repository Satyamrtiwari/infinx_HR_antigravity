"""
embeddings.py
Sentence-transformer model management and semantic similarity computation.

Key design decisions:
  - Model is loaded ONCE via load_model() called from FastAPI lifespan.
    It is NOT loaded at module import time (avoids slow startup / multi-worker issues).
  - Documents are chunked into overlapping 200-word windows before encoding
    to work around the 256-token context limit of all-MiniLM-L6-v2.
  - All chunk embeddings are mean-pooled into a single document vector.
  - Zero-vector guard prevents NaN cosine similarity.
"""
import logging
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

_MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


# ── Model lifecycle ───────────────────────────────────────────────────────────

def load_model() -> None:
    """
    Load the sentence-transformer model into memory.
    Call this once during app startup (lifespan event).
    """
    global _model
    logger.info(f"Loading embedding model: {_MODEL_NAME} ...")
    _model = SentenceTransformer(_MODEL_NAME)
    logger.info(f"Embedding model '{_MODEL_NAME}' loaded successfully.")


def get_model() -> SentenceTransformer:
    """Return the loaded model, raising if not initialized."""
    if _model is None:
        raise RuntimeError(
            "Embedding model is not loaded. "
            "Ensure load_model() is called in the app lifespan startup event."
        )
    return _model


# ── Chunking ──────────────────────────────────────────────────────────────────

def _chunk_text(
    text: str,
    chunk_size: int = 200,
    overlap: int = 50,
) -> list[str]:
    """
    Split text into overlapping word chunks.

    Args:
        text:       Input text.
        chunk_size: Words per chunk (model handles ~256 tokens ≈ 200 words).
        overlap:    Words of overlap between consecutive chunks.

    Returns:
        List of text chunks. Always has at least one element.
    """
    words = text.split()
    if not words:
        return [""]

    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start += chunk_size - overlap

    return chunks


# ── Encoding ──────────────────────────────────────────────────────────────────

def encode_document(text: str) -> np.ndarray:
    """
    Encode a document of any length by chunking and mean-pooling.

    Returns a 1-D numpy array (embedding vector).
    """
    model = get_model()
    chunks = _chunk_text(text)
    embeddings = model.encode(chunks, batch_size=32, show_progress_bar=False)
    # Mean pool across all chunks → single document vector
    return np.mean(embeddings, axis=0)


# ── Similarity ────────────────────────────────────────────────────────────────

def compute_semantic_similarity(resume_text: str, jd_text: str) -> float:
    """
    Compute cosine similarity between a resume and a JD.

    Returns a float in [0.0, 1.0].
    Returns 0.0 if either document is empty or produces a zero vector.
    """
    if not resume_text.strip() or not jd_text.strip():
        logger.warning("Empty text passed to semantic similarity — returning 0.0")
        return 0.0

    resume_emb = encode_document(resume_text)
    jd_emb = encode_document(jd_text)

    # Guard: zero vector → cosine similarity would be NaN (0/0)
    if np.linalg.norm(resume_emb) == 0 or np.linalg.norm(jd_emb) == 0:
        logger.warning("Zero embedding vector detected — returning 0.0")
        return 0.0

    score = float(cosine_similarity([resume_emb], [jd_emb])[0][0])
    score = float(np.clip(score, 0.0, 1.0))

    logger.debug(f"Semantic similarity: {score:.4f}")
    return score