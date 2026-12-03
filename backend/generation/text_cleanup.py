"""Sanitization utilities for PDF-extracted text and citation excerpts."""

from __future__ import annotations

import re

_KERNING_FIXES: tuple[tuple[str, str], ...] = (
    (r"\bTh\s+e\b", "The"),
    (r"\bth\s+e\b", "the"),
    (r"\bt\s+otal\b", "total"),
    (r"\bco\s+ntrol\b", "control"),
    (r"\bevidenc\s+e\b", "evidence"),
    (r"\bfollow-\s+up\b", "follow-up"),
    (r"\bhealth-\s+care\b", "health-care"),
    (r"\bself-\s+care\b", "self-care"),
    (r"\bca\s+mpaigning\b", "campaigning"),
    (r"\bimpro\s+vement\b", "improvement"),
)

_LIGATURE_TABLE = str.maketrans(
    {
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
    }
)

_KEEP_HYPHEN_PREFIXES = frozenset(
    {
        "alcohol",
        "anti",
        "age",
        "birth",
        "blood",
        "child",
        "co",
        "community",
        "cost",
        "cross",
        "drug",
        "evidence",
        "first",
        "follow",
        "health",
        "high",
        "home",
        "iron",
        "life",
        "long",
        "low",
        "middle",
        "moderate",
        "multi",
        "non",
        "over",
        "person",
        "point",
        "post",
        "pre",
        "primary",
        "re",
        "school",
        "second",
        "self",
        "short",
        "single",
        "sub",
        "third",
        "time",
        "under",
        "water",
        "well",
    }
)


def _rejoin_line_break_hyphens(text: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        left, right = match.group(1), match.group(2)
        if left.casefold() in _KEEP_HYPHEN_PREFIXES:
            return f"{left}-{right}"
        return f"{left}{right}"

    return re.sub(r"\b([a-zA-Z]{3,})-\s+([a-z]{2,})\b", _replace, text)


def clean_pdf_text(text: str) -> str:
    """Strip PDF running headers, inline superscript reference lists, and kerning breaks."""
    cleaned = " ".join(text.translate(_LIGATURE_TABLE).split())

    # Strip WHO running headers and part/section banners
    cleaned = re.sub(
        r"\bWHO\s*\|\s*[^•\n]{5,110}?\b\d{1,3}\b(?:\s+(?:Remarks(?:\s+and\s+recommendations)?|Recommendations(?:\s+and\s+remarks)?|Summary|Background|Introduction))?",
        " ",
        cleaned,
    )
    cleaned = re.sub(
        r"\bGuideline:\s+[^•\n]{15,130}?\s+\d{1,3}\s*(?=[•▪■])",
        " ",
        cleaned,
    )
    cleaned = re.sub(
        r"\bWHO\s+guidelines?\s+(?:for|on)\s+[^•\n]{15,130}?\s+\d{1,3}\b",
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
    cleaned = re.sub(
        r"\b(?:Remarks(?:\s+and\s+recommendations)?|Recommendations(?:\s+and\s+remarks)?)\s+(?=[•▪■])",
        "",
        cleaned,
    )

    # Fix common PDF kerning splits and line-break hyphenation
    for pattern, repl in _KERNING_FIXES:
        cleaned = re.sub(pattern, repl, cleaned)
    cleaned = _rejoin_line_break_hyphens(cleaned)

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

    # Clean leading section numbers like "22. Impact of improved hand hygiene" or "1 Air pollution..."
    cleaned = re.sub(r"^(?:\.\s*)?\d{1,3}(?:\.\d{1,2})?\.?\s+(?=[A-Z])", "", cleaned)

    # Collapse repeated periods/spaces and leading stray punctuation
    cleaned = re.sub(r"\.\.+", ".", cleaned)
    cleaned = re.sub(r"\s+([.,;:])", r"\1", cleaned)
    cleaned = cleaned.lstrip(". ")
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
