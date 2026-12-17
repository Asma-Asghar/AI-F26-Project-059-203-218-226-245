"""Input normalization and validation for reports."""

from datetime import date
import re
from typing import Any


class ValidationError(ValueError):
    """Raised when a report contains invalid or incomplete information."""


REQUIRED_FIELDS = ("name", "category", "description", "color", "location", "date")


def normalize_text(value: Any) -> str:
    """Return normalized lowercase text with punctuation collapsed to spaces."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", str(value or "").casefold())).strip()


def validate_report(data: dict[str, Any]) -> dict[str, str]:
    """Validate report fields and return normalized string values."""
    cleaned = {key: str(data.get(key, "") or "").strip() for key in REQUIRED_FIELDS}
    cleaned["contact"] = str(data.get("contact", "") or "").strip()
    cleaned["image"] = str(data.get("image", "") or "").strip()

    missing = [field for field in REQUIRED_FIELDS if not cleaned[field]]
    if missing:
        raise ValidationError("Please complete: " + ", ".join(missing).title())

    if len(cleaned["name"]) > 100:
        raise ValidationError("Item name must be 100 characters or fewer.")
    if len(cleaned["description"]) > 1000:
        raise ValidationError("Description must be 1000 characters or fewer.")
    if len(cleaned["location"]) > 160:
        raise ValidationError("Location must be 160 characters or fewer.")

    try:
        parsed_date = date.fromisoformat(cleaned["date"])
    except ValueError as exc:
        raise ValidationError("Date must use YYYY-MM-DD format.") from exc
    if parsed_date > date.today():
        raise ValidationError("Date cannot be in the future.")

    cleaned["name"] = re.sub(r"\s+", " ", cleaned["name"])
    cleaned["category"] = re.sub(r"\s+", " ", cleaned["category"])
    cleaned["color"] = re.sub(r"\s+", " ", cleaned["color"])
    cleaned["location"] = re.sub(r"\s+", " ", cleaned["location"])
    cleaned["description"] = re.sub(r"\s+", " ", cleaned["description"])
    return cleaned
