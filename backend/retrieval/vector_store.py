"""ChromaDB adapter with fast vectorized hybrid BM25 + dense reranking."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from backend.ingestion.chunking import DocumentChunk
from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType

_QUERY_STOPWORDS = frozenset(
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
        "im",
        "in",
        "is",
        "it",
        "know",
        "me",
        "my",
        "need",
        "of",
        "on",
        "or",
        "our",
        "please",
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
    term_set: frozenset[str]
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
    lower = text.casefold()
    if (
        len(re.findall(r"\b(?:19|20)\d{2}\b", text)) >= 3
        or lower.count("et al.") >= 2
        or len(re.findall(r"\b\d{2,4}\.\s+[A-Z][a-z]+\s+[A-Z]", text)) >= 2
    ):
        penalty += 0.35
    if (
        len(re.findall(r"\b\d{1,2}\.\d{1,2}\s+[A-Z]", text)) >= 3
        or bool(re.search(r"\.{4,}", text))
        or (
            "contents" in lower
            and ("foreword" in lower or "acknowledgements" in lower or "abbreviations" in lower)
        )
    ):
        penalty += 0.30
    if any(
        marker in lower
        for marker in (
            "appendix 1",
            "further reading and resources",
            "research needs and limitations",
        )
    ):
        penalty += 0.25
    if re.search(r"[a-zA-Z]&[a-zA-Z]|h1p://", text):
        penalty += 0.35
    if len(text.strip()) < 120:
        penalty += 0.15
    return penalty


class ChromaVectorStore:
    """Persistent Chroma collection with inverted-index BM25 + numpy cosine reranking."""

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
        self._entries: list[_IndexedEntry] | None = None
        self._idx_by_id: dict[str, int] = {}
        self._postings: dict[str, list[tuple[int, int]]] = {}
        self._emb_matrix: np.ndarray | None = None
        self._idf: dict[str, float] = {}
        self._avg_dl: float = 1.0

    def count(self) -> int:
        """Return total number of chunks currently stored in the collection."""
        try:
            return int(self._collection.count())
        except Exception as exc:
            raise VectorStoreError("Could not count document chunks") from exc

    def warmup(self) -> None:
        """Build the in-memory inverted index and embedding matrix at server startup."""
        self._ensure_lexical_index()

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
            self._entries = None
            self._idx_by_id = {}
            self._postings = {}
            self._emb_matrix = None
        except Exception as exc:
            raise VectorStoreError("Could not index document chunks") from exc

    def _ensure_lexical_index(self) -> None:
        if self._entries is not None:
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
        raw_embeddings = result.get("embeddings")

        entries: list[_IndexedEntry] = []
        idx_by_id: dict[str, int] = {}
        postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        total_len = 0

        for idx, (document, metadata_dict) in enumerate(zip(documents, metadatas)):
            terms = _tokenize_terms(document)
            counts = Counter(terms)
            for term, tf in counts.items():
                postings[term].append((idx, tf))
            total_len += len(terms)
            cid = metadata_dict["chunk_id"]
            entries.append(
                _IndexedEntry(
                    chunk_id=cid,
                    text=document,
                    norm_text=_normalize_words(document),
                    metadata=_metadata_from_storage(metadata_dict),
                    term_set=frozenset(counts),
                    doc_len=max(len(terms), 1),
                    quality_penalty=_compute_quality_penalty(document),
                )
            )
            idx_by_id[cid] = idx

        n_docs = len(entries)
        self._avg_dl = (total_len / n_docs) if n_docs > 0 else 1.0
        self._idf = {
            term: math.log(1.0 + (n_docs - len(plist) + 0.5) / (len(plist) + 0.5))
            for term, plist in postings.items()
        }

        if n_docs > 0 and raw_embeddings is not None and len(raw_embeddings) == n_docs:
            mat = np.asarray(raw_embeddings, dtype=np.float32)
            norms = np.linalg.norm(mat, axis=1, keepdims=True)
            norms = np.where(norms == 0.0, 1.0, norms)
            self._emb_matrix = mat / norms
        else:
            self._emb_matrix = None

        self._entries = entries
        self._idx_by_id = idx_by_id
        self._postings = dict(postings)

    def _bm25_scores(
        self,
        query_terms: list[str],
        *,
        source_type: SourceType | None = None,
    ) -> dict[int, float]:
        self._ensure_lexical_index()
        if not self._entries or not query_terms:
            return {}

        k1 = 1.5
        b = 0.75
        scores: dict[int, float] = defaultdict(float)
        entries = self._entries
        avg_dl = self._avg_dl

        for term in dict.fromkeys(query_terms):
            plist = self._postings.get(term)
            if not plist:
                continue
            idf = self._idf[term]
            for doc_idx, tf in plist:
                if source_type is not None and entries[doc_idx].metadata.source_type is not source_type:
                    continue
                denom = tf + k1 * (1.0 - b + b * (entries[doc_idx].doc_len / avg_dl))
                scores[doc_idx] += idf * ((tf * (k1 + 1.0)) / denom)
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
            if total == 0:
                return ()
            n_results = min(candidate_k, total)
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
        bm25_by_idx = self._bm25_scores(query_terms, source_type=source_type)
        candidates: dict[str, RetrievedChunk] = {c.chunk_id: c for c in dense_chunks}

        bm25_by_id: dict[str, float] = {}
        entries = self._entries or []
        for doc_idx, score in bm25_by_idx.items():
            bm25_by_id[entries[doc_idx].chunk_id] = score

        top_lexical_idxs = sorted(bm25_by_idx, key=bm25_by_idx.__getitem__, reverse=True)[:24]
        q_arr = np.asarray(embedding, dtype=np.float32)
        q_norm = float(np.linalg.norm(q_arr))
        q_unit = (q_arr / q_norm) if q_norm > 0.0 else q_arr

        if self._emb_matrix is not None and len(top_lexical_idxs) > 0 and q_norm > 0.0:
            missing_idxs = [i for i in top_lexical_idxs if entries[i].chunk_id not in candidates]
            if missing_idxs and self._emb_matrix.shape[1] == q_unit.shape[0]:
                sims = self._emb_matrix[missing_idxs] @ q_unit
                for doc_idx, sim in zip(missing_idxs, sims.tolist()):
                    entry = entries[doc_idx]
                    dist = max(0.0, 1.0 - max(-1.0, min(1.0, float(sim))))
                    candidates[entry.chunk_id] = RetrievedChunk(
                        chunk_id=entry.chunk_id,
                        text=entry.text,
                        distance=dist,
                        metadata=entry.metadata,
                    )

        max_bm25 = max((bm25_by_id.get(cid, 0.0) for cid in candidates), default=0.0)
        norm_query = _normalize_words(query_text)
        query_words = norm_query.split()
        unique_q_terms = set(query_terms)

        reranked: list[tuple[float, RetrievedChunk]] = []
        for cid, chunk in candidates.items():
            entry_idx = self._idx_by_id.get(cid)
            entry = entries[entry_idx] if entry_idx is not None else None
            norm_doc = entry.norm_text if entry else _normalize_words(chunk.text)
            penalty = entry.quality_penalty if entry else _compute_quality_penalty(chunk.text)
            doc_terms = entry.term_set if entry else frozenset(_tokenize_terms(chunk.text))

            sem_sim = max(0.0, 1.0 - chunk.distance)
            bm25_norm = (bm25_by_id.get(cid, 0.0) / max_bm25) if max_bm25 > 0.0 else 0.0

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
