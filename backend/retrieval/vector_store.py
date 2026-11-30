"""ChromaDB adapter with inspectable chunk metadata and hybrid reranking."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from backend.ingestion.chunking import DocumentChunk
from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType

_QUERY_STOPWORDS = frozenset(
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
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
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
    }
)


class VectorStoreError(RuntimeError):
    """Raised when the vector store cannot be opened or queried."""


@dataclass(frozen=True)
class RetrievedChunk:
    """A stored chunk and its similarity distance."""

    chunk_id: str
    text: str
    distance: float
    metadata: SourceMetadata


@dataclass(frozen=True)
class _IndexedEntry:
    chunk_id: str
    text: str
    norm_text: str
    metadata: SourceMetadata
    embedding: tuple[float, ...]
    norm: float
    term_counts: Counter[str]
    doc_len: int
    quality_penalty: float


def _read_date(value: str):
    from datetime import date

    return date.fromisoformat(value) if value else None


def _metadata_from_storage(values: dict[str, str]) -> SourceMetadata:
    return SourceMetadata(
        source_id=values["source_id"],
        source_type=SourceType(values["source_type"]),
        title=values["title"],
        publisher_or_owner=values["publisher_or_owner"],
        source_uri=values["source_uri"],
        page_or_section=values["page_or_section"],
        published_date=_read_date(values.get("published_date", "")),
        effective_date=_read_date(values.get("effective_date", "")),
        reviewed_date=_read_date(values.get("reviewed_date", "")),
        version=values["version"],
        approval_status=ApprovalStatus(values["approval_status"]),
        language=values["language"],
        topic=values["topic"],
    )


def _tokenize_terms(text: str) -> list[str]:
    tokens = [tok for tok in re.findall(r"[a-z0-9]+", text.casefold()) if len(tok) > 1]
    content = [tok for tok in tokens if len(tok) > 2 and tok not in _QUERY_STOPWORDS]
    return content or tokens


def _normalize_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def _compute_quality_penalty(text: str) -> float:
    penalty = 0.0
    if (
        len(re.findall(r"\b(?:19|20)\d{2}\b", text)) >= 3
        or text.casefold().count("et al.") >= 2
        or len(re.findall(r"\b\d{2,4}\.\s+[A-Z][a-z]+\s+[A-Z]", text)) >= 2
    ):
        penalty += 0.35
    if (
        len(re.findall(r"\b\d{1,2}\.\d{1,2}\s+[A-Z]", text)) >= 3
        or bool(re.search(r"\.{4,}", text))
    ):
        penalty += 0.30
    if len(text.strip()) < 120:
        penalty += 0.15
    return penalty


def _cosine_distance(a: list[float], norm_a: float, b: tuple[float, ...], norm_b: float) -> float:
    if norm_a == 0.0 or norm_b == 0.0 or len(a) != len(b):
        return 1.0
    dot = sum(x * y for x, y in zip(a, b))
    sim = max(-1.0, min(1.0, dot / (norm_a * norm_b)))
    return max(0.0, 1.0 - sim)


class ChromaVectorStore:
    """Persistent Chroma collection with hybrid dense + lexical reranking."""

    def __init__(self, path: Path, collection_name: str = "who_health") -> None:
        try:
            import chromadb
        except ImportError as exc:
            raise VectorStoreError(
                "Vector indexing requires the pinned chromadb dependency"
            ) from exc
        try:
            self._collection = chromadb.PersistentClient(path=str(path)).get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as exc:
            raise VectorStoreError(f"Could not open Chroma collection: {collection_name}") from exc
        self._lexical_entries: list[_IndexedEntry] | None = None
        self._lexical_by_id: dict[str, _IndexedEntry] = {}
        self._idf: dict[str, float] = {}
        self._avg_dl: float = 1.0

    def count(self) -> int:
        """Return total number of chunks currently stored in the collection."""
        try:
            return int(self._collection.count())
        except Exception as exc:
            raise VectorStoreError("Could not count document chunks") from exc

    def add_chunks(
        self,
        chunks: tuple[DocumentChunk, ...],
        embeddings: list[list[float]],
        *,
        batch_size: int = 500,
    ) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("Each document chunk must have exactly one embedding")
        if batch_size <= 0:
            raise ValueError("batch_size must be greater than zero")
        if not chunks:
            return
        try:
            for start in range(0, len(chunks), batch_size):
                batch_chunks = chunks[start : start + batch_size]
                batch_embeddings = embeddings[start : start + batch_size]
                self._collection.upsert(
                    ids=[chunk.chunk_id for chunk in batch_chunks],
                    documents=[chunk.text for chunk in batch_chunks],
                    embeddings=batch_embeddings,
                    metadatas=[
                        {**chunk.metadata.to_storage_dict(), "chunk_id": chunk.chunk_id}
                        for chunk in batch_chunks
                    ],
                )
            self._lexical_entries = None
            self._lexical_by_id = {}
        except Exception as exc:
            raise VectorStoreError("Could not index document chunks") from exc

    def _ensure_lexical_index(self) -> None:
        if self._lexical_entries is not None:
            return
        try:
            result = self._collection.get(
                where={"approval_status": ApprovalStatus.APPROVED.value},
                include=["documents", "metadatas", "embeddings"],
            )
        except Exception as exc:
            raise VectorStoreError("Could not load chunks for hybrid search") from exc

        documents = result.get("documents") or []
        metadatas = result.get("metadatas") or []
        embeddings = result.get("embeddings")
        if embeddings is None:
            embeddings = [[] for _ in documents]

        entries: list[_IndexedEntry] = []
        by_id: dict[str, _IndexedEntry] = {}
        df: Counter[str] = Counter()
        total_len = 0

        for document, metadata_dict, raw_vec in zip(documents, metadatas, embeddings):
            vec = tuple(float(v) for v in raw_vec)
            norm = math.sqrt(sum(v * v for v in vec))
            terms = _tokenize_terms(document)
            counts = Counter(terms)
            for term in counts:
                df[term] += 1
            total_len += len(terms)
            entry = _IndexedEntry(
                chunk_id=metadata_dict["chunk_id"],
                text=document,
                norm_text=_normalize_words(document),
                metadata=_metadata_from_storage(metadata_dict),
                embedding=vec,
                norm=norm,
                term_counts=counts,
                doc_len=max(len(terms), 1),
                quality_penalty=_compute_quality_penalty(document),
            )
            entries.append(entry)
            by_id[entry.chunk_id] = entry

        n_docs = len(entries)
        self._avg_dl = (total_len / n_docs) if n_docs > 0 else 1.0
        self._idf = {
            term: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }
        self._lexical_entries = entries
        self._lexical_by_id = by_id

    def _bm25_scores(
        self,
        query_terms: list[str],
        *,
        source_type: SourceType | None = None,
    ) -> dict[str, float]:
        self._ensure_lexical_index()
        if not self._lexical_entries or not query_terms:
            return {}

        k1 = 1.5
        b = 0.75
        unique_terms = list(dict.fromkeys(query_terms))
        scores: dict[str, float] = {}
        for entry in self._lexical_entries:
            if source_type is not None and entry.metadata.source_type is not source_type:
                continue
            score = 0.0
            for term in unique_terms:
                tf = entry.term_counts.get(term, 0)
                if tf == 0:
                    continue
                idf = self._idf.get(term, 0.0)
                denom = tf + k1 * (1.0 - b + b * (entry.doc_len / self._avg_dl))
                score += idf * ((tf * (k1 + 1.0)) / denom)
            if score > 0.0:
                scores[entry.chunk_id] = score
        return scores

    def search(
        self,
        embedding: list[float],
        *,
        top_k: int = 4,
        source_type: SourceType | None = None,
        query_text: str | None = None,
    ) -> tuple[RetrievedChunk, ...]:
        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")
        where: dict[str, str] = {"approval_status": ApprovalStatus.APPROVED.value}
        if source_type is not None:
            where["source_type"] = source_type.value

        candidate_k = max(top_k * 6, 24) if query_text else top_k
        try:
            total = self.count()
            n_results = min(candidate_k, total) if total > 0 else candidate_k
            if total == 0:
                return ()
            result = self._collection.query(
                query_embeddings=[embedding],
                n_results=n_results,
                where=where,
                include=["documents", "distances", "metadatas"],
            )
        except Exception as exc:
            raise VectorStoreError("Could not query document chunks") from exc

        documents = result.get("documents", [[]])[0]
        distances = result.get("distances", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]

        dense_chunks = [
            RetrievedChunk(
                chunk_id=metadata["chunk_id"],
                text=document,
                distance=float(distance),
                metadata=_metadata_from_storage(metadata),
            )
            for document, distance, metadata in zip(documents, distances, metadatas)
        ]

        if not query_text or not query_text.strip():
            return tuple(dense_chunks[:top_k])

        query_terms = _tokenize_terms(query_text)
        bm25_map = self._bm25_scores(query_terms, source_type=source_type)
        candidates: dict[str, RetrievedChunk] = {c.chunk_id: c for c in dense_chunks}

        top_lexical_ids = sorted(bm25_map, key=bm25_map.__getitem__, reverse=True)[:24]
        norm_query_vec = math.sqrt(sum(v * v for v in embedding))
        for cid in top_lexical_ids:
            if cid in candidates:
                continue
            entry = self._lexical_by_id[cid]
            dist = _cosine_distance(embedding, norm_query_vec, entry.embedding, entry.norm)
            candidates[cid] = RetrievedChunk(
                chunk_id=entry.chunk_id,
                text=entry.text,
                distance=dist,
                metadata=entry.metadata,
            )

        max_bm25 = max((bm25_map.get(cid, 0.0) for cid in candidates), default=0.0)
        norm_query = _normalize_words(query_text)
        query_words = norm_query.split()
        unique_q_terms = set(query_terms)

        reranked: list[tuple[float, RetrievedChunk]] = []
        for cid, chunk in candidates.items():
            entry = self._lexical_by_id.get(cid)
            norm_doc = entry.norm_text if entry else _normalize_words(chunk.text)
            penalty = entry.quality_penalty if entry else _compute_quality_penalty(chunk.text)
            doc_terms = set(entry.term_counts) if entry else set(_tokenize_terms(chunk.text))

            sem_sim = max(0.0, 1.0 - chunk.distance)
            bm25_norm = (bm25_map.get(cid, 0.0) / max_bm25) if max_bm25 > 0.0 else 0.0

            phrase_bonus = 0.0
            if len(query_words) >= 2 and norm_query in norm_doc:
                phrase_bonus = 0.25
            elif len(query_terms) >= 2 and " ".join(query_terms) in norm_doc:
                phrase_bonus = 0.20
            elif unique_q_terms and unique_q_terms.issubset(doc_terms):
                phrase_bonus = 0.10

            score = (0.50 * sem_sim) + (0.25 * bm25_norm) + phrase_bonus - penalty
            reranked.append((score, chunk))

        reranked.sort(key=lambda item: item[0], reverse=True)
        return tuple(chunk for _, chunk in reranked[:top_k])
