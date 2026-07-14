"""
Utility helper functions for the Healthcare NLP Assistant backend.

Provides input sanitisation and small formatting/labeling helpers shared
across the NLP pipeline and API routes.
"""

import html
import re


def sanitize_input(text: str) -> str:
    """Clean and validate raw user input before it enters the NLP pipeline.

    Strips leading/trailing whitespace, collapses internal whitespace,
    escapes HTML-sensitive characters, and enforces basic length rules.

    Args:
        text: Raw input string from the client.

    Returns:
        Cleaned string safe to pass to the NLP components.

    Raises:
        ValueError: If the input is empty, not a string, or exceeds the
            configured maximum length.
    """
    from config import Config

    if text is None or not isinstance(text, str):
        raise ValueError("Input must be a non-empty string.")

    cleaned = text.strip()

    if not cleaned:
        raise ValueError("Input cannot be empty.")

    if len(cleaned) > Config.MAX_INPUT_LENGTH:
        raise ValueError(
            f"Input exceeds maximum allowed length of {Config.MAX_INPUT_LENGTH} characters."
        )

    # Collapse repeated whitespace/newlines into single spaces
    cleaned = re.sub(r"\s+", " ", cleaned)

    # Escape any embedded HTML to prevent injection when rendered by the frontend
    cleaned = html.escape(cleaned)

    # Unescape common medical shorthand punctuation that html.escape
    # over-escapes (quotes/apostrophes are fine to keep readable)
    cleaned = cleaned.replace("&quot;", '"').replace("&#x27;", "'")

    return cleaned


def calculate_confidence_label(confidence: float) -> str:
    """Convert a numeric confidence score into a human-readable label.

    Args:
        confidence: Float between 0 and 1.

    Returns:
        One of ``'high'``, ``'medium'``, ``'low'``.
    """
    from config import Config

    if confidence >= Config.HIGH_CONFIDENCE:
        return "high"
    if confidence >= Config.MEDIUM_CONFIDENCE:
        return "medium"
    return "low"


def format_entity_for_display(entity: dict) -> dict:
    """Normalise an entity dict for consistent API/frontend consumption.

    Args:
        entity: Raw entity dict (from NERExtractor).

    Returns:
        Entity dict with guaranteed keys: text, label, start, end, confidence.
    """
    return {
        "text": entity.get("text", ""),
        "label": entity.get("label", "UNKNOWN"),
        "start": entity.get("start", 0),
        "end": entity.get("end", 0),
        "confidence": entity.get("confidence", 0.0),
    }


def truncate_text(text: str, max_length: int = 200) -> str:
    """Truncate text to a maximum length, adding an ellipsis if cut.

    Args:
        text: Input string.
        max_length: Maximum number of characters to keep.

    Returns:
        Truncated string.
    """
    if len(text) <= max_length:
        return text
    return text[:max_length].rstrip() + "…"
