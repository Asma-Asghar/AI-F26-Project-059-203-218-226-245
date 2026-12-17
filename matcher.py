"""Explainable weighted scoring for lost and found item reports."""

from datetime import date
from difflib import SequenceMatcher
import re
from typing import Any

import numpy as np

from config import SCORE_WEIGHTS
from validators import normalize_text


def tokens(value: Any) -> set[str]:
    return {token for token in re.findall(r"\b[\w'-]+\b", normalize_text(value)) if len(token) > 1}


def jaccard_similarity(left: Any, right: Any) -> float:
    """Measure keyword overlap using intersection over union."""
    left_tokens, right_tokens = tokens(left), tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def text_similarity(left: Any, right: Any) -> float:
    """Combine word overlap with character similarity for robust short labels."""
    left_text, right_text = normalize_text(left), normalize_text(right)
    if not left_text or not right_text:
        return 0.0
    if left_text == right_text:
        return 1.0
    overlap = jaccard_similarity(left_text, right_text)
    sequence = SequenceMatcher(None, left_text, right_text).ratio()
    return min(1.0, max(overlap, sequence * 0.85))


def date_similarity(left: Any, right: Any) -> float:
    """Score nearby dates on a 30-day linear decay; identical dates score 1."""
    try:
        days = abs((date.fromisoformat(str(left)) - date.fromisoformat(str(right))).days)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, 1.0 - days / 30.0)


def category_compatible(left: dict[str, Any], right: dict[str, Any]) -> bool:
    """Require the same category, with Other only compatible with Other."""
    return normalize_text(left.get("category")) == normalize_text(right.get("category"))


def score_reports(lost: dict[str, Any], found: dict[str, Any]) -> dict[str, Any]:
    """Return a 0–100 heuristic score and per-factor normalized breakdown."""
    factors = {
        "name": text_similarity(lost.get("name"), found.get("name")),
        "description": text_similarity(lost.get("description"), found.get("description")),
        "category": float(category_compatible(lost, found)),
        "location": text_similarity(lost.get("location"), found.get("location")),
        "color": text_similarity(lost.get("color"), found.get("color")),
        "date": date_similarity(lost.get("date"), found.get("date")),
    }
    score = float(np.dot(
        np.array([factors[key] for key in SCORE_WEIGHTS], dtype=float),
        np.array(list(SCORE_WEIGHTS.values()), dtype=float),
    ) * 100)
    return {"score": round(max(0.0, min(100.0, score)), 2), "factors": factors}


def match_strength(score: float) -> str:
    if score >= 85:
        return "Strong Match"
    if score >= 70:
        return "Potential Match"
    return "Weak Match"


def rank_matches(
    lost: dict[str, Any],
    found_reports: list[dict[str, Any]],
    threshold: float = 45,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Return compatible non-resolved reports meeting the configured threshold."""
    ranked = []
    if lost.get("status") == "resolved":
        return ranked
    for found in found_reports:
        if found.get("status") == "resolved" or not category_compatible(lost, found):
            continue
        result = score_reports(lost, found)
        if result["score"] >= threshold:
            ranked.append({**found, **result, "strength": match_strength(result["score"])})
    ranked.sort(key=lambda result: result["score"], reverse=True)
    return ranked[:limit] if limit is not None else ranked
