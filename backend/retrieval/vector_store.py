"""ChromaDB adapter with inspectable chunk metadata."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend.ingestion.chunking import DocumentChunk
from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType


class VectorStoreError(RuntimeError):
    """Raised when the vector store cannot be opened or queried."""


@dataclass(frozen=True)
class RetrievedChunk:
    """A stored chunk and its similarity distance."""

    chunk_id: str
    text: str
    distance: float
    metadata: SourceMetadata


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


class ChromaVectorStore:
    """Persistent Chroma collection for one embedding model and source domain."""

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

    def add_chunks(self, chunks: tuple[DocumentChunk, ...], embeddings: list[list[float]]) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("Each document chunk must have exactly one embedding")
        if not chunks:
            return
        try:
            self._collection.upsert(
                ids=[chunk.chunk_id for chunk in chunks],
                documents=[chunk.text for chunk in chunks],
                embeddings=embeddings,
                metadatas=[
                    {**chunk.metadata.to_storage_dict(), "chunk_id": chunk.chunk_id}
                    for chunk in chunks
                ],
            )
        except Exception as exc:
            raise VectorStoreError("Could not index document chunks") from exc

    def search(
        self,
        embedding: list[float],
        *,
        top_k: int = 4,
        source_type: SourceType | None = None,
    ) -> tuple[RetrievedChunk, ...]:
        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")
        where: dict[str, str] = {"approval_status": ApprovalStatus.APPROVED.value}
        if source_type is not None:
            where["source_type"] = source_type.value
        try:
            result = self._collection.query(
                query_embeddings=[embedding],
                n_results=top_k,
                where=where,
                include=["documents", "distances", "metadatas"],
            )
        except Exception as exc:
            raise VectorStoreError("Could not query document chunks") from exc

        documents = result.get("documents", [[]])[0]
        distances = result.get("distances", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        return tuple(
            RetrievedChunk(
                chunk_id=metadata["chunk_id"],
                text=document,
                distance=distance,
                metadata=_metadata_from_storage(metadata),
            )
            for document, distance, metadata in zip(documents, distances, metadatas)
        )
