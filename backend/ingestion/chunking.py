"""Paragraph-aware chunking that carries provenance into every chunk."""

from __future__ import annotations

from dataclasses import dataclass

from .extractor import ExtractedPage
from .metadata import SourceMetadata


class ChunkingError(ValueError):
    """Raised when chunking parameters cannot produce valid chunks."""


@dataclass(frozen=True)
class DocumentChunk:
    """A retrieval unit with enough metadata to produce a real citation."""

    chunk_id: str
    text: str
    page_number: int
    metadata: SourceMetadata


def _split_long_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    step = chunk_size - overlap
    return [text[start : start + chunk_size] for start in range(0, len(text), step)]


def _page_chunks(text: str, chunk_size: int, overlap: int) -> list[str]:
    paragraphs = [" ".join(part.split()) for part in text.split("\n\n")]
    paragraphs = [paragraph for paragraph in paragraphs if paragraph]
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        if len(paragraph) > chunk_size:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_long_text(paragraph, chunk_size, overlap))
            continue
        candidate = f"{current} {paragraph}".strip()
        if current and len(candidate) > chunk_size:
            chunks.append(current)
            current = f"{current[-overlap:]} {paragraph}".strip()
        else:
            current = candidate

    if current:
        chunks.append(current)
    return chunks


def chunk_pages(
    pages: tuple[ExtractedPage, ...],
    *,
    chunk_size: int = 900,
    overlap: int = 180,
) -> tuple[DocumentChunk, ...]:
    """Split pages into bounded chunks while preserving page provenance."""
    if chunk_size <= 0:
        raise ChunkingError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ChunkingError("overlap must be non-negative and smaller than chunk_size")

    chunks: list[DocumentChunk] = []
    for page in pages:
        for page_chunk in _page_chunks(page.text, chunk_size, overlap):
            chunk_index = len(chunks)
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{page.metadata.source_id}-p{page.page_number}-c{chunk_index}",
                    text=page_chunk,
                    page_number=page.page_number,
                    metadata=page.metadata,
                )
            )
    return tuple(chunks)
