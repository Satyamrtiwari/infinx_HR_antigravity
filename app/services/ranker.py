"""
ranker.py
Sorts and ranks candidates by final_score.
Assigns rank positions (1 = best).
"""
import logging

logger = logging.getLogger(__name__)


def rank_candidates(candidates: list[dict]) -> list[dict]:
    """
    Sort candidates by final_score descending and assign rank numbers.

    Args:
        candidates: List of candidate result dicts from score_candidate().

    Returns:
        The same list, sorted and with 'rank' field set (1 = highest score).
    """
    if not candidates:
        return []

    # Sort descending by final_score, then by name for tie-breaking
    ranked = sorted(
        candidates,
        key=lambda c: (-c.get("final_score", 0.0), c.get("name", "").lower()),
    )

    for position, candidate in enumerate(ranked, start=1):
        candidate["rank"] = position

    scores = [c["final_score"] for c in ranked]
    logger.info(
        f"Ranked {len(ranked)} candidates | "
        f"Top: {scores[0]:.1f} | "
        f"Lowest: {scores[-1]:.1f} | "
        f"Average: {sum(scores)/len(scores):.1f}"
    )

    return ranked
