"""Manifest-driven document ingestion for the approved corpus layout."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .chunking import DocumentChunk, chunk_pages
from .extractor import DocumentExtractionError, extract_pdf
from .metadata import ApprovalStatus, SourceMetadata, SourceType


class IngestionError(RuntimeError):
    """Raised when a corpus manifest or document cannot be ingested."""


def _read_optional_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _metadata_from_manifest(entry: dict[str, object]) -> SourceMetadata:
    try:
        return SourceMetadata(
            source_id=str(entry["source_id"]),
            source_type=SourceType(str(entry["source_type"])),
            title=str(entry["title"]),
            publisher_or_owner=str(entry["publisher_or_owner"]),
            source_uri=str(entry["source_uri"]),
            page_or_section=str(entry.get("page_or_section", "")),
            published_date=_read_optional_date(entry.get("published_date")),
            effective_date=_read_optional_date(entry.get("effective_date")),
            reviewed_date=_read_optional_date(entry.get("reviewed_date")),
            version=str(entry["version"]),
            approval_status=ApprovalStatus(str(entry["approval_status"])),
            language=str(entry["language"]),
            topic=str(entry["topic"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise IngestionError(
            f"Invalid source metadata for {entry.get('source_id', '<unknown>')}"
        ) from exc


def load_manifest(manifest_path: Path) -> tuple[dict[str, object], ...]:
    """Load and validate the JSON source manifest."""
    try:
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IngestionError(f"Could not read manifest: {manifest_path}") from exc
    if not isinstance(entries, list):
        raise IngestionError("Manifest root must be a JSON list")
    return tuple(entries)


def ingest_pdf_manifest(
    manifest_path: Path,
    *,
    chunk_size: int = 900,
    overlap: int = 180,
) -> tuple[DocumentChunk, ...]:
    """Extract and chunk every PDF listed beside a manifest file."""
    corpus_directory = manifest_path.parent
    chunks: list[DocumentChunk] = []
    for entry in load_manifest(manifest_path):
        chunks.extend(
            ingest_pdf_entry(
                entry,
                corpus_directory,
                chunk_size=chunk_size,
                overlap=overlap,
            )
        )
    return tuple(chunks)


def ingest_pdf_entry(
    entry: dict[str, object],
    corpus_directory: Path,
    *,
    chunk_size: int = 900,
    overlap: int = 180,
) -> tuple[DocumentChunk, ...]:
    """Extract and chunk one manifest entry for incremental indexing."""
    try:
        filename = str(entry["filename"])
        metadata = _metadata_from_manifest(entry)
        pages = extract_pdf(corpus_directory / filename, metadata)
        return chunk_pages(pages, chunk_size=chunk_size, overlap=overlap)
    except (KeyError, TypeError, ValueError, DocumentExtractionError) as exc:
        source_id = entry.get("source_id", "<unknown>")
        raise IngestionError(f"Could not ingest source {source_id}") from exc
