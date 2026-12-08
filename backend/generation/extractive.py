"""Deterministic, intent-aware extractive generator strictly grounded in retrieved PDF passages."""

from __future__ import annotations

import math
import re
import time
from collections import Counter
from typing import Protocol

import httpx

from backend.retrieval.query_normalization import (
    detect_query_intent,
    extract_target_subject,
    normalize_retrieval_query,
)
from backend.retrieval.vector_store import RetrievedChunk

from .ollama_client import (
    GeneratedAnswer,
    GenerationError,
    OllamaGenerator,
    build_citations,
)
from .text_cleanup import clean_excerpt, clean_pdf_text, strip_sentence_heading_prefix

_STOPWORDS = frozenset(
    {
        "a",
        "about",
        "am",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "by",
        "can",
        "could",
        "dealing",
        "diagnosed",
        "did",
        "do",
        "does",
        "experiencing",
        "feel",
        "feeling",
        "for",
        "from",
        "get",
        "getting",
        "got",
        "had",
        "has",
        "have",
        "having",
        "how",
        "i",
        "im",
        "in",
        "is",
        "it",
        "know",
        "many",
        "me",
        "much",
        "my",
        "need",
        "of",
        "on",
        "or",
        "our",
        "please",
        "should",
        "suffer",
        "suffering",
        "tell",
        "that",
        "the",
        "their",
        "think",
        "this",
        "to",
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
        "would",
        "you",
        "your",
    }
)

_GENERIC_FILLER_PATTERNS: tuple[str, ...] = (
    "last 20 years",
    "have been published between",
    "described within the context",
    "varying definitions",
    "increasing interest in the subject",
    "further reading and resources",
    "research needs and limitations",
    "identified the following questions as priorities",
    "this section provides further reading",
    "differential diagnosis tables below",
    "dedicated to serving patients and healthcare providers",
    "complete examination menu, and bundled diagnostic test profiles",
    "included below for complete transparency",
    "published across the amdc website",
    "on behalf of the",
    "global campaign to reduce",
)

_GARBLED_ENCODING_PATTERN = re.compile(r"[a-zA-Z]&[a-zA-Z]|h1p://|A1ermath|\uf067")
_BOILERPLATE_HEADING_PATTERN = re.compile(
    r"\b(?:APPENDIX\s+\d|ACKNOWLEDGEMENTS?|FOREWORD|TABLE\s+OF\s+CONTENTS|FURTHER\s+READING\s+AND\s+RESOURCES)\b",
    re.IGNORECASE,
)
_TABLE_FRAGMENT_PATTERN = re.compile(
    r"(?:\bDiagnosis\s+In\s+favour\b|\bIn\s+favour\s+Common\s+causes\b|"
    r"\bDifferential\s+diagnosis\s+of\b.*\bDiagnosis\b|"
    r"\bConditions\s+of\s+interest\b|\bType\s+of\s+tests\b|\bQUESTIONS\s+\d+\.\d+\b|"
    r"\bCLINICAL\s+SERVICES\s*[—–-])",
    re.IGNORECASE,
)
_FINITE_VERB_PATTERN = re.compile(
    r"\b(?:is|are|was|were|be|been|can|may|might|must|should|will|would|could|has|have|had|"
    r"do|does|did|occurs?|lasts?|helps?|causes?|means?|refers?|indicates?|affects?|develops?|"
    r"produces?|clears?|requires?|includes?|offers?|provides?|recommends?|reduces?|increases?|"
    r"prevents?|presents?|begins?|starts?|triggers?|blocks?|swells?|tightens?|arising|arises?)\b",
    re.IGNORECASE,
)
_ABBREV_DOT_PATTERN = re.compile(r"\b(Km|St|Dr|Mr|Mrs|Ms|No|Sr|Jr|Brgy|Bldg|Ave|Rd|vs|Fig|approx)\.", re.IGNORECASE)
_BROKEN_ENDING_PATTERN = re.compile(
    r"(?:\(\s*p\.|\be\.g\.|\bi\.e\.|\bvs\.|\bfig\.|\bno\.|\bInc\.|\[\d+\]\.)$",
    re.IGNORECASE,
)

_TRANSLATION_NOTICES: dict[str, str] = {
    "fil": (
        "Paalala: Wala pang aprubadong salin sa Filipino para sa dokumentong ito, "
        "kaya ipinapakita sa ibaba ang aprubadong teksto sa Ingles. "
        "Makipag-ugnayan sa staff ng AMDC para sa karagdagang paliwanag."
    ),
    "ilo": (
        "Palagip: Awan pay ti naaprobaran a patarus iti Ilocano para iti daytoy a dokumento, "
        "isu a maipakita iti baba ti naaprobaran a teksto iti Ingles. "
        "Makiumankayo kadagiti staff ti AMDC para iti kanayonan a panangilawlawag."
    ),
}

_SECTION_HEADERS: dict[str, str] = {
    "symptoms": "**Additional signs & details:**",
    "causes": "**Other contributing factors:**",
    "prevention": "**Key prevention points:**",
    "recommendation": "**Additional guidance:**",
    "clinic_location_hours": "**Hours & branch details:**",
    "clinic_preparation": "**Fasting details:**",
    "clinic_services": "**Service highlights:**",
    "general": "**Key details:**",
}


class _EmbedderLike(Protocol):
    def embed_query(self, text: str) -> list[float]: ...
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...


def _tokenize(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-z0-9]+", text.casefold())
        if len(token) > 2 and token not in _STOPWORDS
    ]


def _looks_like_bibliography_or_toc(sentence: str) -> bool:
    if sentence.casefold().count("et al.") >= 2:
        return True
    if len(re.findall(r"\b(?:19|20)\d{2}\b", sentence)) >= 3:
        return True
    if re.search(r"\.{4,}", sentence):
        return True
    if re.match(r"^\d{2,4}\.\s+[A-Z][a-z]+\s+[A-Z]", sentence):
        return True
    return False


def _is_usable_sentence(sentence: str) -> bool:
    if len(sentence) < 32 or len(sentence) > 460:
        return False
    if not sentence[0].isupper() and not sentence[0].isdigit():
        return False
    if re.match(r"^[a-zA-Z]{1,2}\s+(?:and|or|of|the|in|to|for|with|by)\b", sentence):
        return False
    if not re.search(r"[.!]$", sentence):
        return False
    if _BROKEN_ENDING_PATTERN.search(sentence):
        return False
    if sentence.count("(") != sentence.count(")"):
        return False
    if sentence.startswith("WHO|") or "WHO |" in sentence:
        return False
    if _GARBLED_ENCODING_PATTERN.search(sentence):
        return False
    if _BOILERPLATE_HEADING_PATTERN.search(sentence):
        return False
    if _TABLE_FRAGMENT_PATTERN.search(sentence):
        return False
    if _looks_like_bibliography_or_toc(sentence):
        return False
    alpha_chars = sum(1 for ch in sentence if ch.isalpha())
    if alpha_chars < 22 or alpha_chars / max(len(sentence), 1) < 0.50:
        return False
    if sum(1 for ch in sentence if ch.islower()) < 14:
        return False
    if not _FINITE_VERB_PATTERN.search(sentence):
        return False
    return True


def _split_complete_sentences(raw_chunk_text: str) -> list[str]:
    """Split chunk text into clean complete PDF sentences, stripping headers & boundary cutoffs."""
    raw_stripped = raw_chunk_text.strip()
    if not raw_stripped:
        return []
    starts_mid_fragment = bool(
        raw_stripped[0].islower()
        or re.match(r"^[a-zA-Z]{1,2}\s+[a-z]", raw_stripped)
    )
    ends_mid_fragment = not bool(
        re.search(r"[.!?](?:\d{1,4}(?:\s*,\s*\d{1,4})*)?$", raw_stripped)
    )
    normalized = clean_pdf_text(raw_chunk_text)
    if not normalized:
        return []

    # Protect abbreviations like "Km. 4" or "Dr. Santos" from false sentence splits
    protected = _ABBREV_DOT_PATTERN.sub(r"\1<DOT>", normalized)
    parts = [
        p.replace("<DOT>", ".")
        for p in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\[“\"])", protected)
    ]
    if starts_mid_fragment and len(parts) > 1:
        parts = parts[1:]
    if ends_mid_fragment and len(parts) > 1:
        parts = parts[:-1]

    results: list[str] = []
    for part in parts:
        sent = re.sub(r"^\d{1,3}(?:\.\d{1,2})?\.?\s+(?=[A-Z])", "", part.strip())
        sent = strip_sentence_heading_prefix(sent)
        if len(sent) > 460:
            continue
        if _is_usable_sentence(sent):
            results.append(sent)
    return results


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _intent_score_adjustment(
    sentence: str,
    *,
    intent: str,
    subject: str,
    question: str,
) -> float:
    """Return a deterministic score bonus/penalty keeping answers strictly on-topic."""
    sl = sentence.casefold()
    ql = question.casefold()
    subj = subject.casefold().strip()
    subj_tokens = [tok for tok in re.findall(r"[a-z0-9]+", subj) if len(tok) > 2]
    asks_about_children = bool(
        re.search(r"\b(?:child|children|infant|baby|newborn|pediatric|paediatric|adolescent|bata|anak)\b", ql)
    )

    adj = 0.0

    # Universal penalty for clinical dosing / hospital order instructions unless asked
    if re.search(r"\b(?:mg/kg|do\s+not\s+give\s+antibiotics|refer\s+to\s+hospital|intravenous|intraosseous|pulse\s+oximetry)\b", sl):
        adj -= 0.25

    if intent == "definition":
        # Strong bonus for direct definitional / descriptive sentences of the subject
        if subj:
            esc = re.escape(subj)
            if re.match(
                rf"^(?:a\s+|an\s+|the\s+)?(?:(?:chronic|acute|arterial)\s+)?{esc}(?:\s*\([^)]*\)|\s+mellitus|\s+disease)?(?:\s*,\s*commonly\s+known\s+as\s+[^,]+,)?\s+"
                rf"(?:is|are|refers\s+to|means|occurs\s+when|may\s+indicate)\b",
                sl,
            ):
                adj += 0.45
            elif re.search(
                rf"\b(?:a\s+|an\s+|the\s+)?(?:(?:chronic|acute)\s+)?{esc}s?\s+(?:is\s+(?:a|an|the|when|one|defined|caused|characterized)|are\s+due\s+to|may\s+indicate)\b",
                sl,
            ):
                adj += 0.38
            elif re.search(rf"\bmost\s+(?:episodes\s+of\s+)?{esc}s?\s+(?:are|is)\s+due\s+to\b", sl):
                adj += 0.34
            elif re.search(rf"\b{esc}\s+(?:lasting|can\s+be\s+caused|is\s+diagnosed\s+if)\b", sl):
                adj += 0.24

        if re.search(
            r"\b(?:is\s+(?:a\s+group\s+of|a\s+chronic|a\s+communicable|an?\s+(?:inflammatory|viral|bacterial|infectious|respiratory|metabolic|lower\s+airway|medical))|"
            r"is\s+defined\s+as|is\s+when\s+the\b|refers\s+to\b)\b",
            sl,
        ):
            adj += 0.22

        # Must actually mention the subject (or one of its core tokens) for definition answers
        if subj_tokens and not any(tok in sl for tok in subj_tokens):
            adj -= 0.28

        # Strongly penalize off-topic tangents when the user only asked "what is X"
        off_topic_def_patterns = (
            r"\bincreased\s+risk\s+of\s+other\s+diseases\b",
            r"\berectile\s+dysfunction\b",
            r"\bcataracts\b",
            r"\bfound\s+in\s+every\s+population\b",
            r"\blow-\s*and\s+middle-income\b",
            r"\bglobal\s+burden\b",
            r"\bestimated\s+by\s+asking\b",
            r"\bmortality\s+is\s+higher\b",
            r"\bmillion\s+people\b",
            r"\bprevalence\s+of\b",
            r"\btreatment\s+for\s+[a-z]+\s+is\s+not\s+available\b",
            r"\boften\s+associated\s+with\s+rhinitis\b",
            r"\baffects\s+both\s+children\s+and\s+adults\b",
            r"\bsub-?divided\b",
            r"\bshould\s+be\s+considered\s+first\s+in\s+any\s+differential\b",
            r"\bin\s+any\s+differential\s+diagnosis\b",
            r"\bcommonest\s+severe\s+illness\s+and\s+cause\s+of\s+death\b",
            r"\byou\s+need\s+to\s+identify\b",
            r"\bneed\s+treatment\s+with\s+antibiotics\b",
            r"\bvery\s+sick\s+children\b",
            r"\bunder-?diagnosed\b",
            r"\bunder-?treated\b",
        )
        if any(re.search(pat, sl) for pat in off_topic_def_patterns):
            adj -= 0.38

        # Penalize pediatric-specific triage/percentiles when the user didn't ask about children
        if not asks_about_children:
            if re.search(r"\b(?:95th\s+percentile|a\s+child\s+with|most\s+children\s+with|each\s+child\s+having|children\s+under\s+five)\b", sl):
                adj -= 0.30

    elif intent == "symptoms":
        if re.search(r"\b(?:symptoms?|signs?|experience|fever|headache|rash|nausea|vomiting|ache|pain|fatigue|cough|wheezing|shortness\s+of\s+breath|typically|common\s+features)\b", sl):
            adj += 0.28
        if re.search(r"\b(?:mortality\s+is\s+higher|infrequent\s+in|attending\s+medical\s+group|imminent\s+death|prevalence)\b", sl):
            adj -= 0.30

    elif intent == "causes":
        if re.search(r"\b(?:caused\s+by|due\s+to|causes?\s+include|common\s+causes?|triggered\s+by|results?\s+from|risk\s+factors?)\b", sl):
            adj += 0.30
        if re.search(r"\b(?:sub-?divided|tables?\s+below|attending\s+medical)\b", sl):
            adj -= 0.32

    elif intent == "prevention":
        if re.search(r"\b(?:prevent|prevention|reduce|avoid|limit|vaccin|immuniz|healthy\s+diet|physical\s+activity|salt|sodium|tobacco|smoking|hand\s+hygiene|control)\b", sl):
            adj += 0.28
        if re.search(r"\b(?:global\s+burden|prevalence|mortality\s+rate|survey)\b", sl):
            adj -= 0.24

    elif intent == "recommendation":
        if re.search(r"\b(?:recommends?|should\s+(?:do|consume|reduce|limit|undertake)|at\s+least|less\s+than|below)\b", sl):
            adj += 0.22
        if re.search(r"\b\d+(?:\s*[–-]\s*\d+)?\s*(?:%|minutes?|hours?|grams?|g\b|mg\b|days?)\b", sl):
            adj += 0.24
        if re.match(r"^it\s+is\s+recommended\s+that:", sl):
            adj -= 0.14

    elif intent == "clinic_location_hours":
        if re.search(r"\b(?:located\s+at|assumption\s+road|vfm\s+building|la\s+trinidad|office\s+hours|monday\s+to\s+saturday|6:00\s*am|5:00\s*pm|closed\s+on\s+sunday|address|branch)\b", sl):
            adj += 0.34
        if re.search(r"\b(?:endoscopy\s+unit|slu\s+hospital|in\s+200[0-9]|in\s+19\d{2}|founded|established\s+in|to\s+serve\s+more\s+patients)\b", sl):
            adj -= 0.36

    elif intent == "clinic_preparation":
        if re.search(r"\b(?:require\s+fasting|overnight\s+fasting|8[–-]10\s+hours|lipid\s+profile|fasting\s+blood\s+sugar|do\s+not\s+require\s+fasting)\b", sl):
            adj += 0.34

    elif intent == "clinic_services":
        if re.search(r"\b(?:accredited|tertiary|clinical\s+chemistry|hematology|urinalysis|microbiology|serology|immunology|histopathology|x-?ray|ultrasound|ecg|2d\s+echo|holter|profiles?|tests?\s+include|offers?)\b", sl):
            adj += 0.28
        if re.search(r"\b(?:dedicated\s+to\s+serving|client-oriented\s+staff)\b", sl):
            adj -= 0.22

    return adj


class ExtractiveGroundedGenerator:
    """Compose straightforward, cleanly organized answers strictly from retrieved PDF sentences."""

    def __init__(self, embedder: _EmbedderLike | None = None, max_sentences: int = 3) -> None:
        self.embedder = embedder
        self.max_sentences = max_sentences

    def generate(
        self,
        question: str,
        chunks: tuple[RetrievedChunk, ...],
        language: str = "en",
        query_embedding: list[float] | None = None,
    ) -> GeneratedAnswer:
        if not question.strip():
            raise ValueError("Question must not be empty")
        if not chunks:
            raise ValueError("At least one retrieved chunk is required")

        intent = detect_query_intent(question)
        subject = extract_target_subject(question)
        normalized_question = normalize_retrieval_query(question) or question
        q_tokens_ordered = _tokenize(normalized_question)
        q_token_set = set(q_tokens_ordered)
        q_bigrams = {
            f"{q_tokens_ordered[i]} {q_tokens_ordered[i + 1]}"
            for i in range(len(q_tokens_ordered) - 1)
        }
        norm_q_phrase = " ".join(re.findall(r"[a-z0-9]+", normalized_question.casefold()))

        raw_candidates: list[tuple[int, int, str, str, set[str]]] = []
        df: Counter[str] = Counter()

        for chunk_idx, chunk in enumerate(chunks):
            sentences = _split_complete_sentences(chunk.text)
            for sent in sentences:
                score_text = clean_pdf_text(sent) or sent
                s_tokens = set(_tokenize(score_text))
                for tok in s_tokens:
                    df[tok] += 1
                raw_candidates.append((chunk_idx, len(raw_candidates), sent, score_text, s_tokens))

        if not raw_candidates:
            used_chunks = chunks[:1]
            cleaned_first = strip_sentence_heading_prefix(
                clean_excerpt(chunks[0].text) or " ".join(chunks[0].text.split())
            )
            body = f"{cleaned_first} [S1]"
            return self._finalize(body, used_chunks, language, mode="extractive")

        n_sent = len(raw_candidates)
        idf = {
            tok: math.log(1.0 + (n_sent + 1.0) / (df.get(tok, 0) + 1.0))
            for tok in q_token_set
        }
        total_q_idf = sum(idf.values()) or 1.0
        total_chunks = max(len(chunks), 1)

        # Fast lexical + intent + chunk-rank pre-scoring across all candidate sentences
        pre_scored: list[tuple[int, int, str, str, set[str], float, float]] = []
        for chunk_idx, pos, sent, score_text, s_tokens in raw_candidates:
            idf_overlap = (
                sum(idf[tok] for tok in (q_token_set & s_tokens)) / total_q_idf
                if q_token_set
                else 0.0
            )
            chunk_rank_bonus = (total_chunks - chunk_idx) / total_chunks
            chunk_sim = max(0.0, 1.0 - float(chunks[chunk_idx].distance))

            sent_norm = " ".join(re.findall(r"[a-z0-9]+", score_text.casefold()))
            phrase_bonus = 0.0
            if len(q_tokens_ordered) >= 2 and norm_q_phrase in sent_norm:
                phrase_bonus = 0.18
            elif q_bigrams and any(bg in sent_norm for bg in q_bigrams):
                phrase_bonus = 0.12

            sent_lower = score_text.casefold()
            filler_penalty = (
                0.22
                if any(pat in sent_lower for pat in _GENERIC_FILLER_PATTERNS)
                else 0.0
            )
            intent_adj = _intent_score_adjustment(
                sent,
                intent=intent,
                subject=subject,
                question=question,
            )

            non_sem_score = (
                (0.28 * idf_overlap)
                + (0.12 * chunk_rank_bonus)
                + phrase_bonus
                + intent_adj
                - filler_penalty
            )
            pre_rank_score = (0.42 * chunk_sim) + non_sem_score
            pre_scored.append((chunk_idx, pos, sent, score_text, s_tokens, non_sem_score, pre_rank_score))

        # Re-embed only top 10 lexical+intent candidates (reusing query_embedding) for speed
        pre_scored.sort(key=lambda item: item[6], reverse=True)
        top_slice = pre_scored[:10]

        scored_candidates: list[tuple[int, int, str, set[str], float]] = []
        if self.embedder is not None and len(top_slice) > 1:
            try:
                q_vec = query_embedding if query_embedding is not None else self.embedder.embed_query(question)
                s_vecs = self.embedder.embed_documents([item[3] for item in top_slice])
                for (chunk_idx, pos, sent, _st, s_tokens, non_sem_score, _), s_vec in zip(top_slice, s_vecs):
                    sem_part = _cosine_similarity(q_vec, s_vec)
                    scored_candidates.append(
                        (chunk_idx, pos, sent, s_tokens, (0.42 * sem_part) + non_sem_score)
                    )
            except Exception:
                scored_candidates = [
                    (c_idx, pos, sent, s_toks, pre_rank)
                    for c_idx, pos, sent, _st, s_toks, _, pre_rank in top_slice
                ]
        else:
            scored_candidates = [
                (c_idx, pos, sent, s_toks, pre_rank)
                for c_idx, pos, sent, _st, s_toks, _, pre_rank in top_slice
            ]

        ranked = sorted(scored_candidates, key=lambda item: item[4], reverse=True)

        # Definition questions stay ultra-concise (1-2 tightly relevant sentences);
        # multi-fact queries return up to max_sentences (default 3).
        sentence_limit = min(self.max_sentences, 2) if intent == "definition" else self.max_sentences
        best_score = ranked[0][4]
        min_secondary_score = (best_score - 0.30) if intent == "definition" else (best_score - 0.42)

        selected: list[tuple[int, int, str, float]] = []
        seen_tokens: list[set[str]] = []

        for chunk_idx, pos, sent, s_tokens, score in ranked:
            if selected and score < min_secondary_score:
                continue
            if any(
                len(s_tokens & prev) / max(len(s_tokens | prev), 1) > 0.62
                for prev in seen_tokens
                if s_tokens and prev
            ):
                continue
            selected.append((chunk_idx, pos, sent, score))
            seen_tokens.append(s_tokens)
            if len(selected) >= sentence_limit:
                break

        # Keep the single strongest, most direct answer FIRST; order any supporting points naturally.
        lead = selected[0]
        supporting = sorted(selected[1:], key=lambda item: (item[0], item[1]))
        ordered = [lead, *supporting]

        chunk_to_marker: dict[int, int] = {}
        used_chunks_list: list[RetrievedChunk] = []
        cited_sentences: list[str] = []
        for chunk_idx, _, sent, _ in ordered:
            if chunk_idx not in chunk_to_marker:
                used_chunks_list.append(chunks[chunk_idx])
                chunk_to_marker[chunk_idx] = len(used_chunks_list)
            marker_num = chunk_to_marker[chunk_idx]
            cited_sentences.append(f"{sent} [S{marker_num}]")

        body = self._format_modern_response(cited_sentences, intent=intent)
        return self._finalize(body, tuple(used_chunks_list), language, mode="extractive")

    def _format_modern_response(self, cited_sentences: list[str], *, intent: str) -> str:
        """Format verbatim cited sentences like a clean, straightforward modern chatbot."""
        if len(cited_sentences) == 1:
            return cited_sentences[0]

        # Straightforward definitions read best as clean, direct prose (no awkward bullet dump)
        if intent == "definition":
            return "\n\n".join(cited_sentences)

        lead = cited_sentences[0]
        details = cited_sentences[1:]
        header = _SECTION_HEADERS.get(intent, "**Key details:**")
        bullet_block = "\n".join(f"• {line}" for line in details)
        return f"{lead}\n\n{header}\n{bullet_block}"

    def _finalize(
        self,
        body: str,
        chunks: tuple[RetrievedChunk, ...],
        language: str,
        *,
        mode: str,
    ) -> GeneratedAnswer:
        notice = _TRANSLATION_NOTICES.get(language)
        text = f"{notice}\n\n{body}" if notice else body
        return GeneratedAnswer(
            text=text,
            citations=build_citations(chunks),
            generation_mode=mode,
        )


class HybridGenerator:
    """Use local Ollama when reachable, with instant negative-cached extractive fallback."""

    def __init__(
        self,
        ollama: OllamaGenerator,
        extractive: ExtractiveGroundedGenerator,
        mode: str = "auto",
        negative_cache_seconds: float = 60.0,
    ) -> None:
        self.ollama = ollama
        self.extractive = extractive
        self.mode = mode
        self.negative_cache_seconds = negative_cache_seconds
        self._ollama_offline_until: float = 0.0

    def _probe_ollama_ready(self) -> bool:
        now = time.monotonic()
        if now < self._ollama_offline_until:
            return False
        probe_url = self.ollama.base_url.replace("://localhost", "://127.0.0.1") + "/api/tags"
        try:
            res = httpx.get(probe_url, timeout=httpx.Timeout(0.2, connect=0.2))
            if res.status_code < 500:
                return True
        except httpx.HTTPError:
            pass
        self._ollama_offline_until = now + self.negative_cache_seconds
        return False

    def warmup(self) -> None:
        """Check Ollama reachability once at startup so offline requests cost 0ms."""
        if self.mode == "auto":
            self._probe_ollama_ready()

    def generate(
        self,
        question: str,
        chunks: tuple[RetrievedChunk, ...],
        language: str = "en",
        query_embedding: list[float] | None = None,
    ) -> GeneratedAnswer:
        if self.mode == "extractive":
            return self.extractive.generate(
                question, chunks, language=language, query_embedding=query_embedding
            )
        if self.mode == "ollama":
            return self.ollama.generate(question, chunks, language=language)

        if self._probe_ollama_ready():
            try:
                return self.ollama.generate(question, chunks, language=language)
            except GenerationError:
                self._ollama_offline_until = time.monotonic() + self.negative_cache_seconds

        return self.extractive.generate(
            question, chunks, language=language, query_embedding=query_embedding
        )
