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

# Subset of operational queries not published on the official AMDC website
# (pricing, billing, HMO/PhilHealth, discounts, parking) that must keep strict
# abstention rules so they never falsely match general service/test listings.
_UNPUBLISHED_OPERATIONAL_PATTERN = re.compile(
    r"\b(?:"
    r"price|prices|pricing|cost|costs|fee|fees|magkano|bayad|presyo|"
    r"how\s+much\s+(?:is|are|does|for|would\s+it\s+cost)|"
    r"billing|payment|pay|discount|senior\s+citizen|pwd|hmo|philhealth|"
    r"insurance|parking"
    r")\b",
    re.IGNORECASE,
)

_GREETING_PREFIX = re.compile(
    r"^(?:(?:hi|hello|hey|yo|ugh|ow|ouch|good\s+(?:morning|afternoon|evening)|kumusta|kamusta|"
    r"man|bro|bruh|dude|mate|doc|doctor|sir|ma'?am|pare|pre|tol|ate|kuya)[\s,!.:-]+)+",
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
    r"i(?:'m|\s+am)|"
    r"i\s+(?:have|got|suffer\s+from|feel|keep\s+getting|keep\s+having|caught)|"
    r"i've\s+got|"
    r"(?:my\s+(?:mom|mother|dad|father|parent|child|son|daughter|baby|wife|husband|"
    r"partner|brother|sister|friend|family\s+member)|someone\s+i\s+know)\s+"
    r"(?:has|got|is\s+(?:having|experiencing|suffering\s+from|feeling)|suffers\s+from|was\s+diagnosed\s+with)"
    r")\s+"
    r"(?:a\s+bad\s+|a\s+really\s+bad\s+|a\s+|an\s+|the\s+|some\s+)?|"
    r"(?:may|meron|mayroon)\s+(?:akong\s+)?"
    r")",
    re.IGNORECASE,
)

_MY_METRIC_HIGH_PATTERN = re.compile(
    r"^my\s+(blood\s+pressure|bp|blood\s+sugar|sugar|glucose)\s+is\s+(high|low|elevated)\b",
    re.IGNORECASE,
)

_MY_BODY_PART_SYMPTOM_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"\bmy\s+(?:stomach|tummy|belly|abdomen|gut)\s+"
            r"(?:hurts?|aches?|is\s+(?:hurting|aching|sore|painful|cramping|upset|killing\s+me))\b",
            re.IGNORECASE,
        ),
        "stomach ache",
    ),
    (
        re.compile(
            r"\bmy\s+head\s+(?:is\s+spinning|feels\s+dizzy)\b",
            re.IGNORECASE,
        ),
        "dizziness",
    ),
    (
        re.compile(
            r"\bmy\s+head\s+(?:hurts?|aches?|is\s+(?:hurting|aching|pounding|throbbing|killing\s+me))\b",
            re.IGNORECASE,
        ),
        "headache",
    ),
    (
        re.compile(
            r"\bmy\s+throat\s+(?:hurts?|aches?|is\s+(?:hurting|sore|scratchy|painful|swollen|dry))\b",
            re.IGNORECASE,
        ),
        "sore throat",
    ),
    (
        re.compile(
            r"\bmy\s+(?:lower\s+)?back\s+(?:hurts?|aches?|is\s+(?:hurting|aching|sore|painful|stiff|killing\s+me))\b",
            re.IGNORECASE,
        ),
        "low back pain",
    ),
    (
        re.compile(
            r"\bmy\s+ears?\s+(?:hurts?|aches?|(?:is|are)\s+(?:hurting|aching|sore|painful|ringing))\b",
            re.IGNORECASE,
        ),
        "ear pain",
    ),
    (
        re.compile(
            r"\bmy\s+(?:tooth|teeth|gums?)\s+(?:hurts?|aches?|(?:is|are)\s+(?:hurting|aching|sore|painful|swollen|bleeding))\b",
            re.IGNORECASE,
        ),
        "toothache",
    ),
    (
        re.compile(
            r"\bmy\s+eyes?\s+(?:hurts?|aches?|itch(?:es)?|burns?|(?:is|are)\s+"
            r"(?:(?:red|itchy|sore|painful|watery|swollen|irritated)(?:\s+and\s+(?:red|itchy|sore|painful|watery|swollen|irritated))?))\b",
            re.IGNORECASE,
        ),
        "red eye",
    ),
    (
        re.compile(
            r"\bmy\s+nose\s+(?:is\s+(?:runny|running|stuffy|blocked|congested)|won'?t\s+stop\s+running)\b",
            re.IGNORECASE,
        ),
        "runny nose",
    ),
    (
        re.compile(
            r"\bmy\s+(?:body|muscles?|joints?)\s+(?:hurts?|aches?|(?:is|are)\s+(?:aching|sore|painful))\b",
            re.IGNORECASE,
        ),
        "body aches",
    ),
    (
        re.compile(
            r"\bmy\s+skin\s+(?:itches?|is\s+(?:itchy|red|rashy|dry|peeling|breaking\s+out))\b",
            re.IGNORECASE,
        ),
        "skin rash",
    ),
)

_TRAILING_CASUAL_SUFFIX = re.compile(
    r"(?:[\s,]+(?:"
    r"man|bro|bruh|dude|mate|buddy|guys|doc|doctor|sir|ma'?am|pare|pre|tol|ate|kuya|"
    r"ako|ko|po|ba|"
    r"(?:so|really|very)\s+bad(?:ly)?|badly|so\s+much|a\s+lot|right\s+now|today|lately|"
    r"all\s+day|non[\s-]?stop|for\s+days|since\s+yesterday|killing\s+me"
    r"))+$",
    re.IGNORECASE,
)

# Ordered phrase/word replacements mapping Filipino, Ilocano, abbreviations,
# and layperson phrasing onto the formal English terminology used in WHO PDFs.
_CLINICAL_SYNONYM_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    # Filipino / Ilocano multi-word medical expressions
    (re.compile(r"\b(?:alta\s+presyon|mataas\s+(?:ang\s+)?(?:blood\s+pressure|presyon)|high\s+blood)\b", re.I), "hypertension high blood pressure"),
    (re.compile(r"\b(?:masakit\s+(?:ang\s+)?ulo|sakit\s+ng\s+ulo|sakit\s+ti\s+ulo)\b", re.I), "headache"),
    (re.compile(r"\b(?:masakit\s+(?:ang\s+)?tiyan|sakit\s+ng\s+tiyan|pananakit\s+ng\s+tiyan|sakit\s+ti\s+tian|nasakit\s+ti\s+tian)\b", re.I), "abdominal pain stomach ache gastroenteritis"),
    (re.compile(r"\b(?:masakit\s+(?:ang\s+)?lalamunan|sakit\s+ng\s+lalamunan|sakit\s+ti\s+karabukob)\b", re.I), "sore throat pharyngitis tonsillitis"),
    (re.compile(r"\b(?:masakit\s+(?:ang\s+)?likod|sakit\s+ng\s+likod|sakit\s+ti\s+bukot)\b", re.I), "low back pain"),
    (re.compile(r"\b(?:masakit\s+(?:ang\s+)?ngipin|sakit\s+ng\s+ngipin|sakit\s+ti\s+ngipen)\b", re.I), "toothache dental caries"),
    (re.compile(r"\b(?:masakit\s+(?:ang\s+)?tainga|sakit\s+ng\s+tainga|sakit\s+ti\s+lapayag)\b", re.I), "ear pain acute otitis media"),
    (re.compile(r"\b(?:namumula\s+(?:ang\s+)?mata|makati\s+(?:ang\s+)?mata)\b", re.I), "conjunctivitis red eye"),
    (re.compile(r"\b(?:asim\s+ng\s+sikmura|kabag|sikmura)\b", re.I), "dyspepsia epigastric pain abdominal pain gastritis"),
    (re.compile(r"\bmataas\s+(?:ang\s+)?asukal\b", re.I), "diabetes hyperglycaemia blood glucose"),
    # Filipino / Ilocano single-word health terms
    (re.compile(r"\b(?:ubo|uyek)\b", re.I), "cough respiratory infection"),
    (re.compile(r"\b(?:sipon|panateng)\b", re.I), "common cold runny nose upper respiratory infection"),
    (re.compile(r"\btrangkaso\b", re.I), "influenza acute respiratory infection fever"),
    (re.compile(r"\b(?:lagnat|gurigor)\b", re.I), "fever"),
    (re.compile(r"\b(?:pagtatae|agtakki)\b", re.I), "diarrhoea"),
    (re.compile(r"\b(?:nahihilo|pagkahilo|maulaw|ulaw)\b", re.I), "dizziness vertigo"),
    (re.compile(r"\b(?:nasusuka|nagsusuka|pagsusuka|agsarwa)\b", re.I), "nausea vomiting gastroenteritis"),
    (re.compile(r"\bpagtitibi\b", re.I), "constipation"),
    (re.compile(r"\bbalisawsaw\b", re.I), "urinary tract infection dysuria cystitis"),
    (re.compile(r"\b(?:pantal|pangangati)\b", re.I), "skin rash dermatitis"),
    (re.compile(r"\b(?:giniginaw|panginginig)\b", re.I), "chills fever"),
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
    # English abbreviations, US->UK WHO spelling & layperson -> WHO clinical terms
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
    (re.compile(r"\bcough(?:ing)?\b", re.I), "cough difficult breathing acute respiratory infection"),
    (re.compile(r"\bsugar\b", re.I), "free sugars intake"),
    (
        re.compile(
            r"\b(?:stomach\s*ache|stomach\s+pain|stomach\s+cramps?|stomach\s+hurts?|"
            r"tummy\s+ache|tummy\s+hurts?|belly\s+ache|belly\s+pain|belly\s+hurts?|"
            r"upset\s+stomach|abdominal\s+cramps?)\b",
            re.I,
        ),
        "abdominal pain gastroenteritis gastritis",
    ),
    (
        re.compile(
            r"\b(?:heartburn|acid\s+reflux|gerd|indigestion|hyperacidity|acidic\s+stomach)\b",
            re.I,
        ),
        "dyspepsia epigastric pain peptic ulcer gastro-oesophageal reflux",
    ),
    (
        re.compile(r"\b(?:diarrhea|diarrheal|loose\s+stools?|watery\s+stools?|lbm)\b", re.I),
        "diarrhoea acute watery diarrhoea dehydration",
    ),
    (re.compile(r"\bflu\b", re.I), "influenza seasonal influenza acute respiratory infection"),
    (
        re.compile(
            r"\b(?:common\s+cold|runny\s+nose|stuffy\s+nose|blocked\s+nose|nasal\s+congestion|sniffles|"
            r"cold\s+and\s+(?:cough|flu|runny\s+nose|fever))\b",
            re.I,
        ),
        "common cold runny nose upper respiratory tract infection",
    ),
    (
        re.compile(r"\b(?:sore\s+throat|scratchy\s+throat|strep\s+throat)\b", re.I),
        "sore throat pharyngitis tonsillitis",
    ),
    (
        re.compile(r"\b(?:low(?:er)?\s+back\s+pain|back\s*ache|back\s+pain)\b", re.I),
        "low back pain",
    ),
    (
        re.compile(r"\b(?:ear\s*ache|ear\s+pain|ear\s+infection)\b", re.I),
        "ear pain acute otitis media ear infection",
    ),
    (
        re.compile(r"\b(?:red\s+eyes?|pink\s+eye|itchy\s+eyes?|sore\s+eyes?|eye\s+infection)\b", re.I),
        "conjunctivitis red eye infection",
    ),
    (
        re.compile(r"\b(?:urinary\s+tract\s+infection|uti|painful\s+urination|burning\s+when\s+peeing)\b", re.I),
        "urinary tract infection cystitis dysuria",
    ),
    (
        re.compile(r"\b(?:dizzy|dizziness|light[\s-]?headed|vertigo|feeling\s+faint)\b", re.I),
        "dizziness vertigo dehydration anaemia",
    ),
    (
        re.compile(r"\b(?:nauseous|nausea|throwing\s+up|puking)\b", re.I),
        "nausea vomiting gastroenteritis",
    ),
    (
        re.compile(r"\b(?:constipated|constipation)\b", re.I),
        "constipation abdominal pain",
    ),
    (
        re.compile(r"\b(?:allergies|allergy|hay\s+fever|sneezing)\b", re.I),
        "allergic rhinitis sneezing asthma",
    ),
    (
        re.compile(r"\b(?:skin\s+rash|hives|itchy\s+skin|ringworm|scabies|eczema)\b", re.I),
        "skin rash dermatitis common skin diseases",
    ),
    (
        re.compile(r"\b(?:body\s+aches?|muscle\s+aches?|chills|shivering)\b", re.I),
        "fever influenza myalgia acute febrile illness",
    ),
    (
        re.compile(r"\bfood\s+poisoning\b", re.I),
        "foodborne disease diarrhoea vomiting abdominal pain",
    ),
    (
        re.compile(r"\b(?:tooth\s*ache|gum\s+pain)\b", re.I),
        "toothache dental caries oral disease",
    ),
    (re.compile(r"\banemia\b", re.I), "anaemia"),
    (re.compile(r"\bedema\b", re.I), "oedema"),
    (re.compile(r"\bpediatric\b", re.I), "paediatric"),
    (re.compile(r"\bhemorrhage\b", re.I), "haemorrhage"),
)

_FALLBACK_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "aches",
        "aching",
        "ako",
        "all",
        "am",
        "an",
        "and",
        "ang",
        "ano",
        "are",
        "as",
        "at",
        "ate",
        "awful",
        "ba",
        "bad",
        "badly",
        "be",
        "been",
        "being",
        "bro",
        "bruh",
        "buddy",
        "but",
        "by",
        "can",
        "caught",
        "could",
        "day",
        "days",
        "dealing",
        "diagnosed",
        "did",
        "do",
        "doc",
        "does",
        "dude",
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
        "guys",
        "had",
        "has",
        "have",
        "having",
        "he",
        "help",
        "her",
        "him",
        "his",
        "horrible",
        "how",
        "hurt",
        "hurting",
        "hurts",
        "i",
        "im",
        "in",
        "info",
        "information",
        "is",
        "it",
        "just",
        "keep",
        "killing",
        "know",
        "ko",
        "kuya",
        "lately",
        "like",
        "lot",
        "maam",
        "man",
        "mate",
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
        "nonstop",
        "now",
        "of",
        "on",
        "or",
        "ouch",
        "our",
        "out",
        "ow",
        "pare",
        "per",
        "please",
        "po",
        "pre",
        "question",
        "really",
        "recently",
        "right",
        "she",
        "should",
        "since",
        "sir",
        "so",
        "some",
        "someone",
        "suffer",
        "suffering",
        "super",
        "tell",
        "terrible",
        "that",
        "the",
        "their",
        "them",
        "they",
        "think",
        "this",
        "to",
        "today",
        "tol",
        "ugh",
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
        "yesterday",
        "yo",
        "you",
        "your",
    }
)


def is_logistics_or_clinic_query(question: str) -> bool:
    """Return True if the question asks about AMDC operational/pricing/logistics details."""
    return bool(_LOGISTICS_GUARD_PATTERN.search(question))


def is_unpublished_operational_query(question: str) -> bool:
    """Return True if the question asks about pricing, billing, HMO, or other unpublished fees."""
    return bool(_UNPUBLISHED_OPERATIONAL_PATTERN.search(question))


def extract_amdc_terms(question: str) -> list[str]:
    """Extract substantive query terms (excluding generic stopwords) for AMDC lexical verification."""
    tokens = [
        tok
        for tok in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", question.casefold())
        if len(tok) >= 3 and tok not in _FALLBACK_STOPWORDS and tok != "dr"
    ]
    return list(dict.fromkeys(tokens))


def _rewrite_body_part_symptoms(text: str) -> str:
    """Rewrite casual 'my <body part> hurts' phrasing into standard symptom phrases."""
    rewritten = text
    for pattern, replacement in _MY_BODY_PART_SYMPTOM_PATTERNS:
        rewritten = pattern.sub(replacement, rewritten)
    return rewritten


def expand_clinical_synonyms(text: str) -> str:
    """Expand common layperson, abbreviated, and Filipino/Ilocano health terms to WHO vocabulary."""
    expanded = _rewrite_body_part_symptoms(text)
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


_DEFINITION_QUERY_PATTERN = re.compile(
    r"^\s*(?:(?:can\s+you\s+)?(?:define|describe|explain)\s+|"
    r"what(?:'s|\s+is|\s+are)\s+(?:a\s+|an\s+|the\s+)?|"
    r"meaning\s+of\s+|ano\s+(?:ba\s+)?ang\s+)",
    re.IGNORECASE,
)

_NON_DEFINITION_FACET_PATTERN = re.compile(
    r"\b(?:symptom|symptoms|sign|signs|cause|causes|caused|prevent|prevention|"
    r"treatment|treatments|recommend|recommendations|guideline|guidelines|"
    r"fasting|test|tests|service|services|hour|hours|location|located|address|"
    r"branch|branches|doctor|doctors|price|cost|fee|how\s+much|how\s+many|"
    r"risk\s+factors?|complications?)\b",
    re.IGNORECASE,
)


def detect_query_intent(question: str) -> str:
    """Classify the user's question into a focused clinical/operational intent."""
    text = " ".join(question.strip().split())
    lower = text.casefold()

    if re.search(r"\b(?:fasting|fast\s+before|prepare\s+for|preparation)\b", lower):
        return "clinic_preparation"
    if re.search(r"\b(?:where\s+is|location|located|address|branch|branches|office\s+hours?|opening\s+hours?|clinic\s+hours?|directions|contact)\b", lower):
        return "clinic_location_hours"
    if re.search(r"\bamdc\b", lower) and re.search(r"\b(?:service|services|laboratory|lab\b|imaging|cardiology|x-?ray|ultrasound|ecg|doctor|doctors|specialist|test\s+menu|profiles?)\b", lower):
        return "clinic_services"
    if re.search(r"\b(?:symptom|symptoms|sign|signs)\b", lower):
        return "symptoms"
    if re.search(r"\b(?:what\s+causes?|causes?\s+of|why\s+do\s+(?:people|you)\s+get|reason\s+for)\b", lower):
        return "causes"
    if re.search(r"\b(?:prevent|prevention|avoid|reduce\s+(?:the\s+)?risk|lower\s+(?:my\s+|the\s+)?risk)\b", lower):
        return "prevention"
    if re.search(r"\b(?:how\s+much|how\s+many|recommended|recommendations?|daily\s+limit|guidelines?)\b", lower):
        return "recommendation"
    if _DEFINITION_QUERY_PATTERN.match(text) and not _NON_DEFINITION_FACET_PATTERN.search(text):
        return "definition"
    return "general"


def extract_target_subject(question: str) -> str:
    """Extract the clean main health topic/subject from a user question."""
    cleaned = " ".join(question.strip().split()).strip(" ?!.,")
    if not cleaned:
        return ""
    candidate = _GREETING_PREFIX.sub("", cleaned).strip()
    candidate = _TRAILING_CASUAL_SUFFIX.sub("", candidate.strip(" ?!.,")).strip(" ?!.,")
    candidate = re.sub(
        r"^(?:(?:can|could|would)\s+you\s+)?(?:please\s+)?"
        r"(?:what(?:'s|\s+is|\s+are)\s+(?:(?:the\s+)?(?:symptoms?|signs?|causes?|meaning|definition)\s+of\s+)?|"
        r"what\s+causes?\s+|(?:define|describe|explain(?:\s+to\s+me)?|tell\s+me\s+(?:more\s+)?about)\s+|"
        r"how\s+(?:to|can\s+(?:i|we|you))\s+prevent\s+|ano\s+(?:ba\s+)?ang\s+)",
        "",
        candidate,
        flags=re.IGNORECASE,
    ).strip()
    candidate = re.sub(r"^(?:a|an|the)\s+", "", candidate, flags=re.IGNORECASE).strip(" ?!.,")
    return candidate or cleaned


def normalize_retrieval_query(question: str) -> str:
    """Strip conversational wrappers and align layperson/multilingual terms with WHO prose.

    Preserves clinic/logistics queries unchanged so they abstain properly when
    not present in the corpus.
    """
    cleaned = " ".join(question.strip().split())
    if not cleaned or is_logistics_or_clinic_query(cleaned):
        return cleaned

    # Keep concise English definition queries like "what is a cough" focused on
    # describing cough rather than expanding into severe pediatric triage terms.
    if detect_query_intent(cleaned) == "definition" and re.search(r"\bcough(?:ing)?\b", cleaned, re.I):
        subject = extract_target_subject(cleaned)
        if subject and subject.casefold() in {"cough", "coughing", "chronic cough"}:
            return f"what is {subject.casefold()}"

    candidate = _GREETING_PREFIX.sub("", cleaned).strip()
    candidate = _TRAILING_CASUAL_SUFFIX.sub("", candidate.strip(" ?!.,")).strip(" ?!.,")

    # Handle "my blood pressure is high" -> "high blood pressure"
    metric_match = _MY_METRIC_HIGH_PATTERN.match(candidate)
    if metric_match:
        candidate = f"{metric_match.group(2)} {metric_match.group(1)}"
    else:
        candidate = _REQUEST_PREFIX.sub("", candidate).strip()
        candidate = _PERSONAL_STATEMENT_PREFIX.sub("", candidate).strip()
        candidate = _rewrite_body_part_symptoms(candidate)
        candidate = _TRAILING_CASUAL_SUFFIX.sub("", candidate.strip(" ?!.,")).strip(" ?!.,")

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
