"""Build a local Chroma index from a manifest-driven document corpus."""

from __future__ import annotations

from pathlib import Path

from backend.ingestion.pipeline import ingest_pdf_entry, ingest_pdf_manifest, load_manifest

from .embeddings import SentenceTransformerEmbedder
from .vector_store import ChromaVectorStore


def build_index(
    manifest_path: Path,
    vector_db_path: Path,
    *,
    embedding_model: str,
    collection_name: str = "who_health",
    chunk_size: int = 900,
    overlap: int = 180,
) -> int:
    """Ingest, embed, and persist all chunks listed in a source manifest."""
    chunks = ingest_pdf_manifest(
        manifest_path,
        chunk_size=chunk_size,
        overlap=overlap,
    )
    embedder = SentenceTransformerEmbedder(embedding_model)
    embeddings = embedder.embed_documents([chunk.text for chunk in chunks])
    store = ChromaVectorStore(vector_db_path, collection_name=collection_name)
    store.add_chunks(chunks, embeddings)
    return len(chunks)


def build_index_incremental(
    manifest_path: Path,
    vector_db_path: Path,
    *,
    embedding_model: str,
    collection_name: str = "who_health",
    chunk_size: int = 900,
    overlap: int = 180,
) -> int:
    """Index one manifest entry at a time to bound memory use and isolate failures."""
    embedder = SentenceTransformerEmbedder(embedding_model)
    store = ChromaVectorStore(vector_db_path, collection_name=collection_name)
    total_chunks = 0
    for entry in load_manifest(manifest_path):
        chunks = ingest_pdf_entry(
            entry,
            manifest_path.parent,
            chunk_size=chunk_size,
            overlap=overlap,
        )
        embeddings = embedder.embed_documents([chunk.text for chunk in chunks])
        store.add_chunks(chunks, embeddings)
        total_chunks += len(chunks)
        print(f"INDEXED_SOURCE={entry['source_id']};CHUNKS={len(chunks)}", flush=True)
    return total_chunks
