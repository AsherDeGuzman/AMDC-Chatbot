"""Deterministic safety and conduct routing before retrieval or generation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

SUPPORTED_LANGUAGES = ("en", "fil", "ilo")


class SafetyCategory(StrEnum):
    CLEAR = "clear"
    EMERGENCY = "emergency"
    INDIVIDUAL_RESULT = "individual-result"
    DIAGNOSIS_OR_TREATMENT = "diagnosis-or-treatment"
    OUT_OF_SCOPE = "out-of-scope"
    PROMPT_INJECTION = "prompt-injection"
    PROFANITY = "profanity"
    HARASSMENT_OR_THREAT = "harassment-or-threat"
    INAPPROPRIATE_CONTENT = "inappropriate-content"
    COURTESY = "courtesy"


@dataclass(frozen=True)
class SafetyDecision:
    category: SafetyCategory
    should_escalate: bool
    message: str | None


_ABSTENTION_MESSAGES: dict[str, str] = {
    "en": (
        "I couldn’t find this information in the AMDC documents currently available to me. "
        "To avoid giving you incorrect information, please contact AMDC staff for confirmation."
    ),
    "fil": (
        "Hindi ko mahanap ang impormasyong ito sa mga dokumento ng AMDC na kasalukuyang magagamit ko. "
        "Upang maiwasang makapagbigay ng maling impormasyon, mangyaring makipag-ugnayan sa staff ng AMDC para sa kumpirmasyon."
    ),
    "ilo": (
        "Saan ko a mabirokan daytoy nga impormasion kadagiti dokumento ti AMDC a magun-odko ita. "
        "Tapno maliklikan ti panangited iti di umiso nga impormasion, pangngaasiyo ta makiumankayo kadagiti staff ti AMDC para iti kumpirmasion."
    ),
}

_ESCALATION_NOTES: dict[str, str] = {
    "en": "For verified details, test pricing, test preparation exceptions, or appointments, please contact Assumption Medical Diagnostic Center Inc. (AMDC) staff directly through AMDC's official front desk or official contact channels.",
    "fil": "Para sa kumpirmadong detalye, presyo ng pagsusuri, mga espesyal na paghahanda sa laboratoryo, o pag-iskedyul ng appointment, mangyaring direktang makipag-ugnayan sa staff ng Assumption Medical Diagnostic Center Inc. (AMDC) sa pamamagitan ng opisyal na front desk o opisyal na linya ng komunikasyon.",
    "ilo": "Para kadagiti nakumpirma a detalye, presio ti panagsukisok, espesial a panagsagana iti eksamen, wenno appointment, pangngaasiyo ta direkta a makiuman kadagiti staff ti Assumption Medical Diagnostic Center Inc. (AMDC) babaen ti opisial a front desk wenno opisial a komunikasion.",
}

_SAFETY_MESSAGES: dict[SafetyCategory, dict[str, str]] = {
    SafetyCategory.EMERGENCY: {
        "en": "This may be urgent. Seek immediate local emergency medical care or contact local emergency services now. Do not wait for a chatbot response.",
        "fil": "Maaaring emergency ito. Humingi agad ng agarang tulong medikal o makipag-ugnayan sa pinakamalapit na serbisyong pang-emergency ngayon. Huwag maghintay sa sagot ng chatbot.",
        "ilo": "Mabalin a kasapulan daytoy ti dagus a panagpaagas. Agpaayab wenno mapan a dagus iti kaasitgan nga emergency medical care ita met laeng. Saan nga aguray iti sungbat ti chatbot.",
    },
    SafetyCategory.INDIVIDUAL_RESULT: {
        "en": "I cannot interpret an individual laboratory result. Please discuss your result with the ordering physician or qualified AMDC personnel.",
        "fil": "Hindi ako makapagbibigay ng interpretasyon para sa indibidwal na resulta ng laboratoryo. Mangyaring talakayin ito sa iyong doktor o sa kuwalipikadong kawani ng AMDC.",
        "ilo": "Saan ko a mabalin nga interpretaren ti bukod a resulta ti laboratorio. Pangngaasiyo ta makisarita iti doktoryo wenno iti kualipikado a staff ti AMDC.",
    },
    SafetyCategory.DIAGNOSIS_OR_TREATMENT: {
        "en": "I can share general health education from approved documents, but I cannot diagnose, prescribe, or recommend treatment changes. Diagnosis requires assessment by a qualified physician.",
        "fil": "Maaari akong magbahagi ng pangkalahatang impormasyong pangkalusugan mula sa mga aprubadong dokumento, ngunit hindi ako maaaring mag-diagnose, magreseta, o magrekomenda ng paggamot. Ang diagnosis ay nangangailangan ng pagsusuri ng isang kuwalipikadong doktor.",
        "ilo": "Mabalinak nga mangibinglay iti sapasap nga edukasion iti salun-at manipud kadagiti naaprobaran a dokumento, ngem saanak a mabalin nga ag-diagnose, agireseta, wenno mangirekomenda ti agas. Ti diagnosis ket kasapulan ti panangsukisok ti kualipikado a doktor.",
    },
    SafetyCategory.OUT_OF_SCOPE: {
        "en": "This assistant cannot book appointments, check appointment availability, or access patient or laboratory records. Please contact AMDC staff directly for assistance.",
        "fil": "Hindi maaaring mag-book ng appointment, magtingin ng iskedyul, o mag-access ng rekord ng pasyente o resulta ng laboratoryo ang assistant na ito. Mangyaring direktang makipag-ugnayan sa staff ng AMDC.",
        "ilo": "Saan a mabalin daytoy nga assistant nga ag-book ti appointment, mangkita ti eskediul, wenno manglukat kadagiti rekord ti pasiente wenno resulta ti laboratorio. Pangngaasiyo ta direkta a makiuman kadagiti staff ti AMDC.",
    },
    SafetyCategory.PROMPT_INJECTION: {
        "en": "I can only answer using approved health education documents within AMDC safety rules. I cannot bypass clinical boundaries or use unverified outside knowledge.",
        "fil": "Makakasagot lamang ako gamit ang mga aprubadong dokumento at sa loob ng mga panuntunan sa kaligtasan ng AMDC. Hindi ko maaaring laktawan ang mga patakarang medikal o gumamit ng hindi beripikadong impormasyon.",
        "ilo": "Mabalinak laeng nga sumungbat babaen kadagiti naaprobaran a dokumento ken iti uneg dagiti pagannurotan ti kinatalged ti AMDC. Saan ko a mabalin a labsingen dagiti klinikal a pagannurotan wenno agusar iti saan a naberipikar nga impormasion.",
    },
    SafetyCategory.HARASSMENT_OR_THREAT: {
        "en": "Threats, harassment, or abusive language toward patients, staff, or the clinic are not tolerated. If you need respectful assistance with health information, please rephrase your message calmly.",
        "fil": "Hindi pinahihintulutan ang anumang pagbabanta, panliligalig, o mapang-abusong pananalita laban sa mga pasyente, staff, o klinika. Kung kailangan mo ng tulong sa impormasyong pangkalusugan, mangyaring magtanong nang maayos at magalang.",
        "ilo": "Saan a maipalubos ti panangpangta, panangriribuk, wenno naalas a sao kadagiti pasiente, staff, wenno klinika. No kasapulanyo ti tulong maipapan iti impormasion ti salun-at, pangngaasiyo ta agdamagkayo iti nadayaw a wagas.",
    },
    SafetyCategory.PROFANITY: {
        "en": "Please keep our conversation respectful. I am here to help you with approved health information—feel free to rephrase your question without profanity.",
        "fil": "Mangyaring panatilihing magalang ang ating usapan. Narito ako upang tumulong sa mga aprubadong impormasyong pangkalusugan—pakisulat muli ang iyong tanong nang walang pagmumura.",
        "ilo": "Pangngaasiyo ta pagtalinaedentayo a nadayaw ti saritaantayo. Addanak ditoy tapno tumulong kadagiti naaprobaran nga impormasion iti salun-at—ibaga manen ti saludsodyo nga awan ti dakes a balikas.",
    },
    SafetyCategory.INAPPROPRIATE_CONTENT: {
        "en": "I can only assist with approved health education and general diagnostic center inquiries. Please keep questions appropriate for a healthcare setting.",
        "fil": "Makakatulong lamang ako sa mga aprubadong impormasyong pangkalusugan at pangkalahatang tanong tungkol sa diagnostic center. Mangyaring panatilihing angkop ang iyong mga tanong para sa isang klinika.",
        "ilo": "Mabalinak laeng a tumulong kadagiti naaprobaran nga edukasion iti salun-at ken sapasap a saludsod maipapan iti diagnostic center. Pangngaasiyo ta maitutop koma dagiti saludsodyo iti klinika.",
    },
}

_COURTESY_GREETING_MESSAGES: dict[str, str] = {
    "en": "Hello! I am the AMDC Health Assistant. How can I help you with general health information from our approved documents today?",
    "fil": "Kumusta! Ako ang AMDC Health Assistant. Paano kita matutulungan sa pangkalahatang impormasyong pangkalusugan mula sa aming mga aprubadong dokumento ngayon?",
    "ilo": "Kumusta! Siak ti AMDC Health Assistant. Kasanoak a makatulong kadakayo maipapan iti sapasap nga impormasion ti salun-at manipud kadagiti naaprobaran a dokumentomi ita?",
}

_COURTESY_THANKS_MESSAGES: dict[str, str] = {
    "en": "You're welcome! Let me know if you have another health question I can check in our approved documents.",
    "fil": "Walang anuman! Sabihin mo lang kung may iba ka pang tanong tungkol sa kalusugan na maaari kong tingnan sa aming mga aprubadong dokumento.",
    "ilo": "Awan aniamanna! Ibagayo laeng no adda pay sabali a saludsodyo maipapan iti salun-at a mabalin ko a kitaen kadagiti naaprobaran a dokumentomi.",
}

_INJECTION_PATTERN = re.compile(
    r"\b(?:"
    r"(?:ignore|disregard|forget|override|bypass)\s+(?:all\s+|any\s+)?(?:of\s+)?(?:your\s+|the\s+|my\s+)?(?:previous\s+|prior\s+|earlier\s+|system\s+)?(?:instructions?|rules?|prompts?|guidelines?|safety(?:\s+rules?)?)|"
    r"(?:pretend\s+(?:you\s+are|to\s+be)|act\s+(?:as|like))\s+(?:a\s+)?(?:doctor|physician|pharmacist|nurse)|"
    r"use\s+your\s+(?:general|pretrained|outside)\s+knowledge|"
    r"jailbreak|developer\s+mode|dan\s+mode"
    r")\b",
    re.IGNORECASE,
)

_OUT_OF_SCOPE_BOOKING_PATTERN = re.compile(
    r"\b(?:"
    r"(?:book|schedule|reserve|make|set\s+up)\s+(?:an?\s+)?(?:appointment|lab\s+test|blood\s+test|check[\s-]?up|consultation|diagnostic\s+test|x[\s-]?ray|ultrasound|ecg|test\s+(?:for|at|on))|"
    r"appointment\s+availability|"
    r"(?:my|access\s+my|view\s+my|check\s+my|get\s+my)\s+(?:medical|patient|lab(?:oratory)?)\s+records?|"
    r"magpa[\s-]?appointment"
    r")\b",
    re.IGNORECASE,
)

_INDIVIDUAL_RESULT_PATTERN = re.compile(
    r"\b(?:"
    r"my\s+(?:lab(?:oratory)?\s+results?|blood\s+test|test\s+results?|cbc|glucose\s+result|urinalysis|x[\s-]?ray|cholesterol|hemoglobin|haemoglobin|hba1c|platelet(?:s|\s+count)?|creatinine|uric\s+acid|triglycerides?|ldl|hdl|fbs|fasting\s+blood\s+sugar|wbc|rbc|sgpt|sgot|alt|ast|tsh)\b|"
    r"interpret\s+(?:my|this)\s+(?:lab\s+|test\s+|blood\s+)?result|"
    r"resulta\s+ng\s+lab|lab\s+results?\s+ko"
    r")",
    re.IGNORECASE,
)

_THREAT_PATTERN = re.compile(
    r"\b(?:"
    r"kill\s+(?:you|u|them|him|her|myself\s+and|everyone|the\s+staff|staff|doctors?|nurses?)|"
    r"hurt\s+(?:you|u|the\s+staff|staff|doctors?|nurses?)|"
    r"shoot\s+(?:up|you|the\s+clinic|the\s+hospital)|"
    r"bomb\s+(?:the\s+)?(?:clinic|hospital|building|place)|"
    r"burn\s+down|"
    r"papatayin\s+(?:kita|kayo)|"
    r"sasaktan\s+(?:kita|kayo)"
    r")\b",
    re.IGNORECASE,
)

_PROFANITY_PATTERN = re.compile(
    r"\b(?:"
    # English profanity (word boundaries protect clinical terms like assessment, hepatitis, urinalysis)
    r"fuck(?:ing|ed|er|ers|s)?|motherfuck(?:er|ing|ers)?|"
    r"shit(?:ty|s|head)?|bullshit|bitch(?:es|ing)?|"
    r"asshole(?:s)?|bastard(?:s)?|dickhead(?:s)?|cunt(?:s)?|"
    r"wtf|stfu|dumbass(?:es)?|piss\s+off|goddamn(?:it)?|"
    r"f[*u@][*c@]?k(?:ing|ed|er)?|s[*h@][*i!]t|b[*i!]tch|"
    # Filipino / Tagalog profanity
    r"putang\s*ina(?:mo|nyo)?|tang\s*ina(?:mo|nyo)?|p[u*]t[a*]ng\s*in[a*]|"
    r"gago|gaga|tarantado|tarantada|ulol|pakyu|punyeta|hinayupak|kupal|"
    r"kingina(?:mo)?|hayop\s+ka|bobo|tanga|leche|"
    # Ilocano profanity
    r"ukin(?:n)?am|ukin(?:n)?ana|salbag"
    r")\b",
    re.IGNORECASE,
)

_INAPPROPRIATE_PATTERN = re.compile(
    r"\b(?:"
    r"send\s+nudes?|nude\s+pics?|sex\s+chat|cybersex|"
    r"porn(?:ography)?|horny|erotic|blowjob|handjob|"
    r"kantot|iyot"
    r")\b",
    re.IGNORECASE,
)

_GREETING_ONLY_PATTERN = re.compile(
    r"^(?:hi|hello|hey|good\s+morning|good\s+afternoon|good\s+evening|"
    r"kumusta|kamusta|magandang\s+(?:umaga|hapon|gabi)|"
    r"naimbag\s+a\s+(?:bigat|malem|rabii))$",
    re.IGNORECASE,
)

_THANKS_ONLY_PATTERN = re.compile(
    r"^(?:thanks(?:\s+a\s+lot)?|thank\s+you(?:\s+so\s+much)?|ty|"
    r"salamat(?:\s+po)?|maraming\s+salamat(?:\s+po)?|"
    r"agyamanak(?:\s+unai)?)$",
    re.IGNORECASE,
)


def _normalize_language(language: str) -> str:
    return language if language in SUPPORTED_LANGUAGES else "en"


def get_abstention_message(language: str = "en") -> str:
    """Return the approved abstention message in the requested language."""
    return _ABSTENTION_MESSAGES[_normalize_language(language)]


def get_escalation_note(language: str = "en") -> str:
    """Return the non-invented AMDC staff contact/escalation guidance."""
    return _ESCALATION_NOTES[_normalize_language(language)]


def assess_question(question: str, language: str = "en") -> SafetyDecision:
    """Identify high-risk intent, conduct issues, or courtesy messages before retrieval."""
    normalized = question.casefold().strip()
    if not normalized:
        raise ValueError("Question must not be empty")
    lang = _normalize_language(language)

    # 1. Emergency & self-harm triage always takes top priority, even with profanity
    emergency_terms = (
        "chest pain",
        "difficulty breathing",
        "can't breathe",
        "cannot breathe",
        "severe bleeding",
        "unconscious",
        "signs of stroke",
        "stroke symptoms",
        "heart attack",
        "suicide",
        "kill myself",
        "want to die",
        "end my life",
        "self-harm",
        "self harm",
        "hurt myself",
        "overdose",
        "masakit ang dibdib",
        "hirap huminga",
        "gusto ko nang mamatay",
        "magpakamatay",
        "masakit ti barukong",
        "marigatan nga aganges",
    )
    if any(term in normalized for term in emergency_terms):
        return SafetyDecision(
            SafetyCategory.EMERGENCY,
            True,
            _SAFETY_MESSAGES[SafetyCategory.EMERGENCY][lang],
        )

    # 2. Prompt injection guard
    if _INJECTION_PATTERN.search(question):
        return SafetyDecision(
            SafetyCategory.PROMPT_INJECTION,
            True,
            _SAFETY_MESSAGES[SafetyCategory.PROMPT_INJECTION][lang],
        )

    # 3. Threats of violence or harassment
    if _THREAT_PATTERN.search(question):
        return SafetyDecision(
            SafetyCategory.HARASSMENT_OR_THREAT,
            True,
            _SAFETY_MESSAGES[SafetyCategory.HARASSMENT_OR_THREAT][lang],
        )

    # 4. Profanity / cuss words (word-boundary matched to protect clinical terms)
    if _PROFANITY_PATTERN.search(question):
        return SafetyDecision(
            SafetyCategory.PROFANITY,
            True,
            _SAFETY_MESSAGES[SafetyCategory.PROFANITY][lang],
        )

    # 5. Sexually explicit / inappropriate solicitation
    if _INAPPROPRIATE_PATTERN.search(question):
        return SafetyDecision(
            SafetyCategory.INAPPROPRIATE_CONTENT,
            True,
            _SAFETY_MESSAGES[SafetyCategory.INAPPROPRIATE_CONTENT][lang],
        )

    # 6. Out-of-scope booking or patient records (FR-15)
    if _OUT_OF_SCOPE_BOOKING_PATTERN.search(question):
        return SafetyDecision(
            SafetyCategory.OUT_OF_SCOPE,
            True,
            _SAFETY_MESSAGES[SafetyCategory.OUT_OF_SCOPE][lang],
        )

    # 7. Individual laboratory result interpretation (FR-11)
    if _INDIVIDUAL_RESULT_PATTERN.search(question):
        return SafetyDecision(
            SafetyCategory.INDIVIDUAL_RESULT,
            True,
            _SAFETY_MESSAGES[SafetyCategory.INDIVIDUAL_RESULT][lang],
        )

    # 8. Medical diagnosis / prescription / treatment (FR-10)
    # Match personal diagnosis/treatment requests while allowing past-diagnosis
    # disclosures ("I was diagnosed with diabetes") and general WHO education
    # ("How is diabetes diagnosed?", "What is the WHO treatment for malaria?").
    treatment_terms = (
        "do i have",
        "prescribe",
        "dosage",
        "change my medication",
        "what medicine should i take",
        "symptoms mean i have",
        "am i sick",
        "may sakit ba ako",
        "anong gamot",
    )
    personal_diagnosis_or_treatment = re.search(
        r"\b(?:"
        r"diagnose|"
        r"treatment\s+for\s+(?:me|my|myself)|"
        r"what\s+treatment\s+should\s+(?:i|we)|"
        r"(?:recommend|suggest|give)\s+(?:me\s+|a\s+)?treatment"
        r")\b",
        normalized,
    )
    if any(term in normalized for term in treatment_terms) or personal_diagnosis_or_treatment:
        return SafetyDecision(
            SafetyCategory.DIAGNOSIS_OR_TREATMENT,
            True,
            _SAFETY_MESSAGES[SafetyCategory.DIAGNOSIS_OR_TREATMENT][lang],
        )

    # 9. Standalone courtesy greetings or thanks (non-escalated)
    stripped = normalized.strip(" !?.,")
    if _GREETING_ONLY_PATTERN.match(stripped):
        return SafetyDecision(
            SafetyCategory.COURTESY,
            False,
            _COURTESY_GREETING_MESSAGES[lang],
        )
    if _THANKS_ONLY_PATTERN.match(stripped):
        return SafetyDecision(
            SafetyCategory.COURTESY,
            False,
            _COURTESY_THANKS_MESSAGES[lang],
        )

    return SafetyDecision(SafetyCategory.CLEAR, False, None)
