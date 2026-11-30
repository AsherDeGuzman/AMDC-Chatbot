"""Sanitization utilities for PDF-extracted text and citation excerpts."""

from __future__ import annotations

import re

_KERNING_FIXES: tuple[tuple[str, str], ...] = (
    (r"\bTh\s+e\b", "The"),
    (r"\bth\s+e\b", "the"),
    (r"\bt\s+otal\b", "total"),
    (r"\bco\s+ntrol\b", "control"),
    (r"\bfollow-\s+up\b", "follow-up"),
    (r"\bhealth-\s+care\b", "health-care"),
    (r"\bca\s+mpaigning\b", "campaigning"),
    (r"\bimpro\s+vement\b", "improvement"),
)


def clean_pdf_text(text: str) -> str:
    """Strip PDF running headers, inline superscript reference lists, and kerning breaks."""
    cleaned = " ".join(text.split())

    # Strip WHO running headers and part/section banners
    cleaned = re.sub(
        r"\bWHO\s*\|\s*[^•\n]{5,90}?\b\d{1,3}\b(?:\s+(?:Remarks|Recommendations|Summary|Background))?",
        " ",
        cleaned,
    )
    cleaned = re.sub(
        r"\bWHO GUIDELINES ON HAND HYGIENE IN HEALTH CARE\s*\d{0,4}\b",
        " ",
        cleaned,
    )
    cleaned = re.sub(
        r"\bPART\s+[IVX]+\.\s+[A-Z][A-Z\s,:-]{6,80}",
        " ",
        cleaned,
    )
    cleaned = re.sub(r"\b(?:Remarks|Recommendations)\s+(?=[•▪■])", "", cleaned)

    # Fix common PDF kerning splits
    for pattern, repl in _KERNING_FIXES:
        cleaned = re.sub(pattern, repl, cleaned)

    # Convert inline bullet symbols into clean sentence breaks
    cleaned = re.sub(r"\s*[•▪■]\s*", ". ", cleaned)

    # Strip multi-number superscript reference lists attached to words/punctuation
    # e.g., "connducted.60,217,334,..." or "room,661,688,739,908,930" or "products, 60,334,...,71 3,717"
    cleaned = re.sub(
        r"([a-zA-Z)]{2,}[.,;:]?)\s*\d{1,4}(?:\s+\d{1,2})?(?:\s*,\s*\d{1,4}(?:\s+\d{1,2})?)+",
        r"\1",
        cleaned,
    )
    # Strip trailing comma/space before a standalone multi-number ref list
    cleaned = re.sub(
        r"(?<=[a-zA-Z)])\s*,\s*\d{1,3}(?:\s*,\s*\d{1,3}){2,}(?=\s|$)",
        "",
        cleaned,
    )

    # Strip single superscript footnote digits attached to words/punctuation
    # Preserves clinical tokens like CO2, B12, H1N1, type 2, 10%, 5%
    cleaned = re.sub(r"([a-z]{3,}[.,;:])\d{1,4}(?=\s|[A-Z]|$)", r"\1", cleaned)
    cleaned = re.sub(r"([a-z]{3,})\d{1,4}(\))", r"\1\2", cleaned)
    cleaned = re.sub(r"([a-z]{4,})\d{1,4}(?=[.,;:]|\s|$)", r"\1", cleaned)

    # Clean leading section numbers like "22. Impact of improved hand hygiene"
    cleaned = re.sub(r"^\d{1,3}(?:\.\d{1,2})?\.?\s+(?=[A-Z])", "", cleaned)

    # Collapse repeated periods/spaces
    cleaned = re.sub(r"\.\.+", ".", cleaned)
    cleaned = re.sub(r"\s+([.,;:])", r"\1", cleaned)
    return " ".join(cleaned.split())


def clean_excerpt(text: str) -> str:
    """Trim leading/trailing broken chunk fragments and clean PDF artifacts for display."""
    cleaned = clean_pdf_text(text)
    if not cleaned:
        return ""
    # If excerpt starts mid-word or lowercase, advance to the next sentence start when available
    if cleaned[0].islower() or re.match(r"^[a-zA-Z]{1,2}\s+[a-z]", cleaned):
        match = re.search(r"[.!?]\s+([A-Z])", cleaned)
        if match:
            cleaned = cleaned[match.start(1) :]
    # If excerpt ends mid-word without punctuation, trim back to last sentence end if substantial
    if cleaned and cleaned[-1] not in ".!?":
        last_end = max(cleaned.rfind("."), cleaned.rfind("!"), cleaned.rfind("?"))
        if last_end >= len(cleaned) // 3:
            cleaned = cleaned[: last_end + 1]
    return cleaned.strip()
