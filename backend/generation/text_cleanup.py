"""Sanitization utilities for PDF-extracted text and citation excerpts."""

from __future__ import annotations

import re

_KERNING_FIXES: tuple[tuple[str, str], ...] = (
    (r"\bTh\s+e\b", "The"),
    (r"\bth\s+e\b", "the"),
    (r"\bther\s+e\b", "there"),
    (r"\bt\s+otal\b", "total"),
    (r"\bco\s+ntrol\b", "control"),
    (r"\bevidenc\s+e\b", "evidence"),
    (r"\bbr\s+eathing\b", "breathing"),
    (r"\bfi\s+rst\b", "first"),
    (r"\bfl\s+uid\b", "fluid"),
    (r"\bfollow-\s+up\b", "follow-up"),
    (r"\bhealth-\s+care\b", "health-care"),
    (r"\bself-\s+care\b", "self-care"),
    (r"\bca\s+mpaigning\b", "campaigning"),
    (r"\bimpro\s+vement\b", "improvement"),
    (r"\bmoderate\s*[-–—]\s*and\s+vigorous\s*[-–—]?\s*intensity\b", "moderate- and vigorous-intensity"),
    (r"\bvigorousintensity\b", "vigorous-intensity"),
    (r"\bmoderateintensity\b", "moderate-intensity"),
    (r"\blow\s*[-–—]\s*and\s+middle\s*[-–—]\s*income\b", "low- and middle-income"),
)

_KEEP_FI_FL_ENDINGS = frozenset({"wifi", "hi-fi", "sci-fi", "lo-fi", "amfi"})


def _rejoin_ligature_splits(text: str) -> str:
    """Repair PDF ligature kerning splits such as 'infl ammatory' or 'airfl ow'."""

    def _replace(match: re.Match[str]) -> str:
        left, right = match.group(1), match.group(2)
        if left.casefold() in _KEEP_FI_FL_ENDINGS:
            return match.group(0)
        return f"{left}{right}"

    return re.sub(r"\b([a-zA-Z]{2,}f[il])\s+([a-z]{2,})\b", _replace, text)


def _rejoin_spaced_hyphens(text: str) -> str:
    """Repair PDF line-wrap hyphens with spaces on both sides (e.g. 'clar - ithromycin')."""
    return re.sub(r"\b([a-zA-Z]{3,})\s+-\s+([a-z]{2,})\b", r"\1\2", text)


# Leading PDF section / chapter / running banner prefixes frequently glued onto the
# start of extracted sentences in WHO & AMDC PDFs.
_SENTENCE_LEADING_BANNER_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Mixed-case/spaced WHO KEY MESSAGES banners like "11BACk Gr OuND kEy MESSAGES Diabetes is..."
    re.compile(r"^(?:\d{1,3}\s*)?[A-Za-z\s]{0,35}\bKEY\s+MESSAGES\s+", re.IGNORECASE),
    # Pocket-book page + section + ALL-CAPS running header, e.g. "202 6.1 COUGH EPIGLOTTITIS Epiglottitis "
    re.compile(r"^\d{1,4}\s+\d{1,2}\.\d{1,2}(?:\.\d{1,2})?\s+[A-Z][A-Z0-9\s/–—-]{2,65}(?=[A-Z][a-z])"),
    # Chapter headers like "CHAPTER 7 Cough or difficult breathing "
    re.compile(
        r"^CHAPTER\s+\d+[A-Z]?\s+(?:[A-Z][a-z]+(?:\s+(?:or|and|of|in|for|the|to|with|[a-z]+)){0,6})\s+(?=[A-Z][a-z])"
    ),
    # Executive summary / numbered ALL-CAPS banners like "EXECUTIVE SUMMARY 2020 1 BACKGROUND "
    re.compile(r"^(?:EXECUTIVE\s+SUMMARY(?:\s+\d{4})?\s+)?(?:\d{1,2}\s+)?[A-Z]{3,}(?:\s+[A-Z0-9—–/-]{2,}){0,6}\s+(?=[A-Z][a-z])"),
    # Evidence grading prefix in WHO guidelines
    re.compile(
        r"^(?:Strong|Conditional)\s+recommendation,\s+(?:high|moderate|low|very\s+low)\s+certainty(?:\s+of)?\s+evidence\s+",
        re.IGNORECASE,
    ),
    # AMDC website PDF section headers glued onto opening sentences
    re.compile(
        r"^(?:Locations,\s+Contact\s+Information,\s+and\s+Office\s+Hours\s+)?"
        r"(?:\d+\.\d+\s+)?(?:AMDC\s+)?(?:Baguio\s+City|La\s+Trinidad)(?:\s+Branch|\s*\([^)]+\))?\s+(?=(?:The\s+)?AMDC\b)"
    ),
    re.compile(r"^Differential\s+diagnosis\s+Note:\s*", re.IGNORECASE),
    re.compile(r"^Laboratory\s+Services\s*\(https?://[^)]+\)\s+", re.IGNORECASE),
    re.compile(r"^Laboratory\s+Department\s+Overview\s+", re.IGNORECASE),
    re.compile(r"^AMDC\s+Laboratory\s+Services,\s+Test\s+Menu\s+&\s+Diagnostic\s+Profiles\s+", re.IGNORECASE),
    # Common WHO subsection heading labels glued onto sentence start
    re.compile(
        r"^(?:Introduction\s+)?(?:Definition\s+of\s+[a-z][a-z0-9\s-]{2,35}|"
        r"Epidemiology(?:\s+and\s+global\s+burden\s+of\s+[a-z][a-z0-9\s-]{2,35})?|"
        r"Other\s+complications|Complications|Prevalence|Background|Overview|"
        r"Clinical\s+presentation|Clinical\s+features|Key\s+clinical\s+features|"
        r"Treatment|Management|Follow-up|History|Examination|Investigations|Diagnosis|"
        r"Referral|Severe\s+[a-z]{3,20})\s+(?=[A-Z][a-z])"
    ),
    # Sub-section numbers with short title before the sentence, e.g. "6.1.7 Chronic cough A chronic cough is..."
    re.compile(r"^\d{1,2}\.\d{1,2}(?:\.\d{1,2})?\s+[A-Z][a-z]+(?:\s+[a-z]+){0,3}\s+(?=[A-Z][a-z])"),
)


def strip_sentence_heading_prefix(sentence: str) -> str:
    """Remove PDF chapter/section heading prefixes glued onto the start of a sentence."""
    cleaned = " ".join(sentence.split()).strip()
    for _ in range(3):
        updated = cleaned
        for pattern in _SENTENCE_LEADING_BANNER_PATTERNS:
            candidate = pattern.sub("", updated, count=1).strip()
            # Only accept stripping when a substantial complete sentence remains
            if candidate and len(candidate) >= 28:
                if candidate[0].islower():
                    candidate = candidate[0].upper() + candidate[1:]
                if candidate[0].isupper() or candidate[0].isdigit():
                    updated = candidate
        if updated == cleaned:
            break
        cleaned = updated

    # Strip duplicated leading title word(s), e.g. "Bronchiolitis Bronchiolitis is..."
    cleaned = re.sub(
        r"^([A-Z][a-z]{3,22}(?:\s+[a-z]{3,18})?)\s+\1\b",
        r"\1",
        cleaned,
    )
    return cleaned

_LIGATURE_TABLE = str.maketrans(
    {
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
        "\u2010": "-",
        "\u2011": "-",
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
    # Replace PDF control chars and private-use/invisible spacer glyphs before normalizing whitespace
    raw_clean = re.sub(r"[\x00-\x1f\x7f-\x9f\u00a0\u2000-\u200f\u2028\u2029\ufeff\uf000-\uf8ff]+", " ", text)
    cleaned = " ".join(raw_clean.translate(_LIGATURE_TABLE).split())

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

    # Fix common PDF kerning splits, ligature splits, and line-break hyphenation
    for pattern, repl in _KERNING_FIXES:
        cleaned = re.sub(pattern, repl, cleaned)
    cleaned = _rejoin_spaced_hyphens(cleaned)
    cleaned = _rejoin_line_break_hyphens(cleaned)
    cleaned = _rejoin_ligature_splits(cleaned)

    # Convert inline bullet symbols into clean sentence breaks
    cleaned = re.sub(r"\s*[•▪■„]\s*", ". ", cleaned)

    # Strip parenthetical numeric academic references like "(50)", "(24, 105, 106)"
    # and internal PDF cross-references like "(Table 30, p. 180)", "(p. 202)", "(see Annex 9)"
    cleaned = re.sub(r"\s*\(\s*\d{1,4}(?:\s*[,–-]\s*\d{1,4})*\s*\)", "", cleaned)
    cleaned = re.sub(
        r"\s*\(\s*(?:see\s+)?(?:Table|Fig(?:ure)?\.?|Annex|Box|Section|Chapter|Counselling\s+box)\s+[A-Za-z0-9.,\s-]{1,25}\)",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s*\(\s*p{1,2}\.\s*\d{1,4}(?:\s*[–-]\s*\d{1,4})?\s*\)", "", cleaned, flags=re.IGNORECASE)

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

    # Clean stray punctuation artifacts like "into:." and repeated periods/spaces
    cleaned = re.sub(r":\s*\.", ":", cleaned)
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
