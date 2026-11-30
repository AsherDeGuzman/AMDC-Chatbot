"""Deterministic extractive generator strictly grounded in retrieved PDF passages."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Protocol

from backend.retrieval.vector_store import RetrievedChunk

from .ollama_client import (
    GeneratedAnswer,
    GenerationError,
    OllamaGenerator,
    build_citations,
)
from .text_cleanup import clean_pdf_text

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "many",
        "much",
        "my",
        "of",
        "on",
        "or",
        "should",
        "that",
        "the",
        "their",
        "this",
        "to",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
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


class _EmbedderLike(Protocol):
    def embed_query(self, text: str) -> list[float]: ...
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...


def _tokenize(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-z0-9]+", text.casefold())
        if len(token) > 2 and token not in _STOPWORDS
    ]


def _clean_sentence(sentence: str) -> str:
    return " ".join(sentence.split()).strip(" •▪■·-")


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
    if len(sentence) < 35 or len(sentence) > 420:
        return False
    if not sentence[0].isupper() and not sentence[0].isdigit():
        return False
    # Reject leading single/two-letter broken fragment like "e and ..."
    if re.match(r"^[a-zA-Z]{1,2}\s+(?:and|or|of|the|in|to|for|with|by)\b", sentence):
        return False
    # Require complete sentence ending punctuation
    if not sentence.endswith((".", "!", "?")):
        return False
    if sentence.startswith("WHO|") or "WHO |" in sentence:
        return False
    if _looks_like_bibliography_or_toc(sentence):
        return False
    alpha_chars = sum(1 for ch in sentence if ch.isalpha())
    if alpha_chars < 22 or alpha_chars / max(len(sentence), 1) < 0.50:
        return False
    if sum(1 for ch in sentence if ch.islower()) < 14:
        return False
    return True


def _split_complete_sentences(raw_chunk_text: str) -> list[str]:
    """Split cleaned chunk text into complete sentences, discarding mid-word boundary cutoffs."""
    raw_stripped = raw_chunk_text.lstrip()
    starts_mid_fragment = bool(
        raw_stripped
        and (
            raw_stripped[0].islower()
            or re.match(r"^[a-zA-Z]{1,2}\s+[a-z]", raw_stripped)
        )
    )
    cleaned = clean_pdf_text(raw_chunk_text)
    if not cleaned:
        return []

    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\[“\"])", cleaned)
    if starts_mid_fragment and len(parts) > 1:
        parts = parts[1:]

    results: list[str] = []
    for part in parts:
        sent = _clean_sentence(part)
        # Strip leading section title prefix if glued before a real sentence
        if len(sent) > 420:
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


class ExtractiveGroundedGenerator:
    """Compose concise, query-focused answers strictly from retrieved PDF sentences."""

    def __init__(self, embedder: _EmbedderLike | None = None, max_sentences: int = 3) -> None:
        self.embedder = embedder
        self.max_sentences = max_sentences

    def generate(
        self,
        question: str,
        chunks: tuple[RetrievedChunk, ...],
        language: str = "en",
    ) -> GeneratedAnswer:
        if not question.strip():
            raise ValueError("Question must not be empty")
        if not chunks:
            raise ValueError("At least one retrieved chunk is required")

        q_tokens_ordered = _tokenize(question)
        q_token_set = set(q_tokens_ordered)
        q_bigrams = {
            f"{q_tokens_ordered[i]} {q_tokens_ordered[i + 1]}"
            for i in range(len(q_tokens_ordered) - 1)
        }
        norm_q_phrase = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))

        raw_candidates: list[tuple[int, int, str, set[str]]] = []
        df: Counter[str] = Counter()

        for chunk_idx, chunk in enumerate(chunks):
            sentences = _split_complete_sentences(chunk.text)
            for sent in sentences:
                s_tokens = set(_tokenize(sent))
                for tok in s_tokens:
                    df[tok] += 1
                raw_candidates.append((chunk_idx, len(raw_candidates), sent, s_tokens))

        if not raw_candidates:
            used_chunks = chunks[:2]
            fallback_lines = []
            for idx, chunk in enumerate(used_chunks, start=1):
                cleaned = clean_pdf_text(chunk.text)
                if cleaned:
                    snippet = cleaned[:280].rsplit(" ", 1)[0].rstrip(",;:") + "..." if len(cleaned) > 280 else cleaned
                    fallback_lines.append(f"• {snippet} [S{idx}]")
            body = "\n".join(fallback_lines) if fallback_lines else clean_pdf_text(chunks[0].text)
            return self._finalize(body, used_chunks, language, mode="extractive")

        n_sent = len(raw_candidates)
        idf = {
            tok: math.log(1.0 + (n_sent + 1.0) / (df.get(tok, 0) + 1.0))
            for tok in q_token_set
        }
        total_q_idf = sum(idf.values()) or 1.0

        sem_scores: list[float] | None = None
        if self.embedder is not None and n_sent > 1:
            try:
                q_vec = self.embedder.embed_query(question)
                s_vecs = self.embedder.embed_documents([item[2] for item in raw_candidates])
                sem_scores = [_cosine_similarity(q_vec, s_vec) for s_vec in s_vecs]
            except Exception:
                sem_scores = None

        scored_candidates: list[tuple[int, int, str, set[str], float]] = []
        total_chunks = max(len(chunks), 1)

        for idx, (chunk_idx, pos, sent, s_tokens) in enumerate(raw_candidates):
            idf_overlap = (
                sum(idf[tok] for tok in (q_token_set & s_tokens)) / total_q_idf
                if q_token_set
                else 0.0
            )
            chunk_rank_bonus = (total_chunks - chunk_idx) / total_chunks
            chunk_sim = max(0.0, 1.0 - float(chunks[chunk_idx].distance))

            sent_norm = " ".join(re.findall(r"[a-z0-9]+", sent.casefold()))
            phrase_bonus = 0.0
            if len(q_tokens_ordered) >= 2 and norm_q_phrase in sent_norm:
                phrase_bonus = 0.18
            elif q_bigrams and any(bg in sent_norm for bg in q_bigrams):
                phrase_bonus = 0.12

            sent_lower = sent.casefold()
            filler_penalty = (
                0.12
                if any(pat in sent_lower for pat in _GENERIC_FILLER_PATTERNS)
                else 0.0
            )

            sem_part = sem_scores[idx] if sem_scores is not None else chunk_sim
            score = (
                (0.48 * sem_part)
                + (0.32 * idf_overlap)
                + (0.15 * chunk_rank_bonus)
                + phrase_bonus
                - filler_penalty
            )
            scored_candidates.append((chunk_idx, pos, sent, s_tokens, score))

        ranked = sorted(scored_candidates, key=lambda item: item[4], reverse=True)
        selected: list[tuple[int, int, str]] = []
        seen_tokens: list[set[str]] = []

        for chunk_idx, pos, sent, s_tokens, _ in ranked:
            if any(
                len(s_tokens & prev) / max(len(s_tokens | prev), 1) > 0.68
                for prev in seen_tokens
                if s_tokens and prev
            ):
                continue
            selected.append((chunk_idx, pos, sent))
            seen_tokens.append(s_tokens)
            if len(selected) >= self.max_sentences:
                break

        selected.sort(key=lambda item: (item[0], item[1]))

        chunk_to_marker: dict[int, int] = {}
        used_chunks_list: list[RetrievedChunk] = []
        lines: list[str] = []
        for chunk_idx, _, sent in selected:
            if chunk_idx not in chunk_to_marker:
                used_chunks_list.append(chunks[chunk_idx])
                chunk_to_marker[chunk_idx] = len(used_chunks_list)
            marker_num = chunk_to_marker[chunk_idx]
            lines.append(f"• {sent} [S{marker_num}]")

        body = "\n".join(lines)
        return self._finalize(body, tuple(used_chunks_list), language, mode="extractive")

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
    """Use local Ollama when available, or fall back to strictly grounded extraction."""

    def __init__(
        self,
        ollama: OllamaGenerator,
        extractive: ExtractiveGroundedGenerator,
        mode: str = "auto",
    ) -> None:
        self.ollama = ollama
        self.extractive = extractive
        self.mode = mode

    def generate(
        self,
        question: str,
        chunks: tuple[RetrievedChunk, ...],
        language: str = "en",
    ) -> GeneratedAnswer:
        if self.mode == "extractive":
            return self.extractive.generate(question, chunks, language=language)
        if self.mode == "ollama":
            return self.ollama.generate(question, chunks, language=language)
        try:
            return self.ollama.generate(question, chunks, language=language)
        except GenerationError:
            return self.extractive.generate(question, chunks, language=language)
