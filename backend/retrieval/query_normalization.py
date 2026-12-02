"""Deterministic query normalization and clinical/multilingual synonym expansion."""

from __future__ import annotations

import re

# Clinic/logistics keywords that must NEVER be stripped away during fallback retrieval,
# so out-of-corpus AMDC operational questions (e.g. "how much is a diabetes test at AMDC?")
# abstain cleanly rather than matching only the embedded medical word.
# Note: Only pricing forms of "how much" ("how much is/are/does/for") match here,
# so quantity questions like "how much sugar can I eat?" or "how much exercise do I need?"
# are NOT treated as clinic pricing inquiries.
_LOGISTICS_GUARD_PATTERN = re.compile(
    r"\b(?:"
    r"amdc|price|prices|pricing|cost|costs|fee|fees|magkano|"
    r"how\s+much\s+(?:is|are|does|for|would\s+it\s+cost)|"
    r"hour|hours|open|opening|close|closing|schedule|location|located|address|"
    r"where\s+is|directions|contact|phone|number|email|branch|parking|"
    r"billing|payment|pay|discount|senior\s+citizen|pwd|hmo|philhealth|"
    r"insurance|turnaround|release|pickup|pick\s+up|walk[\s-]?in|front\s+desk"
    r")\b",
    re.IGNORECASE,
)

_GREETING_PREFIX = re.compile(
    r"^(?:(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|kumusta|kamusta)[\s,!.:-]+)+",
    re.IGNORECASE,
)

_REQUEST_PREFIX = re.compile(
    r"^(?:please\s+)?"
    r"(?:(?:can|could|would)\s+you\s+)?"
    r"(?:"
    r"tell\s+me\s+(?:more\s+)?about|"
    r"explain(?:\s+to\s+me)?|"
    r"give\s+me\s+(?:info|information)\s+(?:about|on)|"
    r"i\s+(?:want|would\s+like)\s+to\s+know\s+(?:more\s+)?about|"
    r"i\s+need\s+(?:info|information)\s+(?:about|on)|"
    r"help\s+(?:me\s+)?with|"
    r"info(?:rmation)?\s+(?:about|on)|"
    r"what\s+about|"
    r"ano\s+(?:ba\s+)?ang"
    r")\s+",
    re.IGNORECASE,
)

_PERSONAL_STATEMENT_PREFIX = re.compile(
    r"^(?:"
    r"(?:i\s+think\s+|i\s+believe\s+|i\s+feel\s+like\s+)?"
    r"(?:"
    r"i(?:'ve|\s+have)\s+been\s+diagnosed\s+with|"
    r"i\s+was\s+diagnosed\s+with|"
    r"i(?:'m|\s+am)\s+(?:having|experiencing|suffering\s+from|dealing\s+with|diagnosed\s+with|feeling)|"
    r"i\s+(?:have|got|suffer\s+from|feel|keep\s+getting|keep\s+having)|"
    r"i've\s+got|"
    r"(?:my\s+(?:mom|mother|dad|father|parent|child|son|daughter|baby|wife|husband|"
    r"partner|brother|sister|friend|family\s+member)|someone\s+i\s+know)\s+"
    r"(?:has|got|is\s+(?:having|experiencing|suffering\s+from|feeling)|suffers\s+from|was\s+diagnosed\s+with)"
    r")\s+"
    r"(?:a\s+|an\s+|the\s+|some\s+)?|"
    r"(?:may|meron|mayroon)\s+(?:akong\s+)?"
    r")",
    re.IGNORECASE,
)

_MY_METRIC_HIGH_PATTERN = re.compile(
    r"^my\s+(blood\s+pressure|bp|blood\s+sugar|sugar|glucose)\s+is\s+(high|low|elevated)\b",
    re.IGNORECASE,
)

_TRAILING_FILIPINO_PARTICLES = re.compile(r"(?:\s+(?:ako|ko|po|ba))+$", re.IGNORECASE)

# Ordered phrase/word replacements mapping Filipino, Ilocano, abbreviations,
# and layperson phrasing onto the formal English terminology used in WHO PDFs.
_CLINICAL_SYNONYM_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    # Filipino / Ilocano multi-word medical expressions
    (re.compile(r"\b(?:alta\s+presyon|mataas\s+(?:ang\s+)?(?:blood\s+pressure|presyon)|high\s+blood)\b", re.I), "hypertension high blood pressure"),
    (re.compile(r"\b(?:masakit\s+(?:ang\s+)?ulo|sakit\s+ng\s+ulo|sakit\s+ti\s+ulo)\b", re.I), "headache"),
    (re.compile(r"\bmataas\s+(?:ang\s+)?asukal\b", re.I), "diabetes hyperglycaemia blood glucose"),
    # Filipino / Ilocano single-word health terms
    (re.compile(r"\b(?:ubo|uyek)\b", re.I), "cough respiratory infection"),
    (re.compile(r"\b(?:lagnat|gurigor)\b", re.I), "fever"),
    (re.compile(r"\b(?:pagtatae|agtakki)\b", re.I), "diarrhoea"),
    (re.compile(r"\b(?:hika|hapo)\b", re.I), "asthma"),
    (re.compile(r"\bpulmonya\b", re.I), "pneumonia"),
    (re.compile(r"\b(?:paninigarilyo|sigarilyo)\b", re.I), "tobacco smoking"),
    (re.compile(r"\behersisyo\b", re.I), "physical activity exercise"),
    (re.compile(r"\bbakuna\b", re.I), "immunization vaccines"),
    (re.compile(r"\bpagpapasuso\b", re.I), "breastfeeding"),
    (re.compile(r"\b(?:buntis|pagbubuntis|masikog)\b", re.I), "pregnancy maternal newborn care"),
    (re.compile(r"\b(?:depresyon|malungkot)\b", re.I), "depression mental health"),
    (re.compile(r"\b(?:pagkabalisa|kaba)\b", re.I), "anxiety mental health"),
    (re.compile(r"\b(?:anak|bata|ubing)\b", re.I), "child"),
    (re.compile(r"\b(?:matanda|nakatatanda|lakay|baket)\b", re.I), "older people"),
    # English abbreviations & layperson -> WHO clinical terms
    (re.compile(r"\bhigh\s+bp\b", re.I), "hypertension high blood pressure"),
    (re.compile(r"\bbp\b", re.I), "blood pressure hypertension"),
    (re.compile(r"\brsv\b", re.I), "respiratory syncytial virus RSV"),
    (re.compile(r"\btb\b", re.I), "tuberculosis"),
    (re.compile(r"\bpolio\b", re.I), "poliovirus poliomyelitis"),
    (re.compile(r"\bblood\s+sugar\b", re.I), "blood glucose diabetes hyperglycaemia"),
    (re.compile(r"\bquit\s+smoking\b", re.I), "tobacco cessation quit smoking"),
    (re.compile(r"\bsmoking\b", re.I), "tobacco smoking"),
    (re.compile(r"\bexercise\b", re.I), "physical activity exercise"),
    (re.compile(r"\bdepressed\b", re.I), "depression depressive disorder mental health"),
    (re.compile(r"\bdepression\b", re.I), "depression depressive disorder mental health"),
    (re.compile(r"\banxious\b", re.I), "anxiety disorder mental health"),
    (re.compile(r"\bcough\b", re.I), "cough difficult breathing acute respiratory infection"),
    (re.compile(r"\bsugar\b", re.I), "free sugars intake"),
)

_FALLBACK_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "ako",
        "am",
        "an",
        "and",
        "ang",
        "ano",
        "are",
        "as",
        "at",
        "ba",
        "be",
        "been",
        "being",
        "but",
        "by",
        "can",
        "could",
        "dealing",
        "diagnosed",
        "did",
        "do",
        "does",
        "eat",
        "experiencing",
        "feel",
        "feeling",
        "for",
        "found",
        "from",
        "get",
        "getting",
        "got",
        "had",
        "has",
        "have",
        "having",
        "he",
        "help",
        "her",
        "him",
        "his",
        "how",
        "i",
        "im",
        "in",
        "info",
        "information",
        "is",
        "it",
        "just",
        "keep",
        "know",
        "ko",
        "lately",
        "like",
        "may",
        "mayroon",
        "me",
        "meron",
        "mine",
        "more",
        "much",
        "my",
        "myself",
        "need",
        "of",
        "on",
        "or",
        "our",
        "out",
        "per",
        "please",
        "po",
        "question",
        "really",
        "recently",
        "she",
        "should",
        "so",
        "some",
        "someone",
        "suffer",
        "suffering",
        "tell",
        "that",
        "the",
        "their",
        "them",
        "they",
        "think",
        "this",
        "to",
        "ve",
        "very",
        "want",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
        "worried",
        "would",
        "you",
        "your",
    }
)


def is_logistics_or_clinic_query(question: str) -> bool:
    """Return True if the question asks about AMDC operational/pricing/logistics details."""
    return bool(_LOGISTICS_GUARD_PATTERN.search(question))


def expand_clinical_synonyms(text: str) -> str:
    """Expand common layperson, abbreviated, and Filipino/Ilocano health terms to WHO vocabulary."""
    expanded = text
    for pattern, replacement in _CLINICAL_SYNONYM_MAP:
        expanded = pattern.sub(replacement, expanded)
    # Deduplicate consecutive repeated words while preserving order
    words = expanded.split()
    deduped: list[str] = []
    seen_lower: set[str] = set()
    for word in words:
        key = word.casefold().strip(".,?!;:")
        if key and key in seen_lower and len(key) > 3:
            continue
        seen_lower.add(key)
        deduped.append(word)
    return " ".join(deduped)


def normalize_retrieval_query(question: str) -> str:
    """Strip conversational wrappers and align layperson/multilingual terms with WHO prose.

    Preserves clinic/logistics queries unchanged so they abstain properly when
    not present in the corpus.
    """
    cleaned = " ".join(question.strip().split())
    if not cleaned or is_logistics_or_clinic_query(cleaned):
        return cleaned

    candidate = _GREETING_PREFIX.sub("", cleaned).strip()

    # Handle "my blood pressure is high" -> "high blood pressure"
    metric_match = _MY_METRIC_HIGH_PATTERN.match(candidate)
    if metric_match:
        candidate = f"{metric_match.group(2)} {metric_match.group(1)}"
    else:
        candidate = _REQUEST_PREFIX.sub("", candidate).strip()
        candidate = _PERSONAL_STATEMENT_PREFIX.sub("", candidate).strip()
        candidate = _TRAILING_FILIPINO_PARTICLES.sub("", candidate).strip(" ?!.,")

    base = candidate if len(candidate) >= 2 else cleaned
    return expand_clinical_synonyms(base)


def extract_content_terms_query(question: str) -> str:
    """Extract substantive topic words for secondary retrieval fallback.

    Returns an empty string for clinic/logistics queries so operational
    questions never falsely match an incidental medical keyword.
    """
    cleaned = " ".join(question.strip().split())
    if not cleaned or is_logistics_or_clinic_query(cleaned):
        return ""

    expanded = expand_clinical_synonyms(cleaned)
    tokens = [
        tok
        for tok in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", expanded.casefold())
        if len(tok) > 1 and tok not in _FALLBACK_STOPWORDS
    ]
    return " ".join(dict.fromkeys(tokens))
