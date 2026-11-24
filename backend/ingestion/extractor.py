"""PDF text extraction with explicit page and source provenance."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from .metadata import SourceMetadata


class DocumentExtractionError(RuntimeError):
    """Raised when a source document cannot be read or contains no text."""


@dataclass(frozen=True)
class ExtractedPage:
    """Text extracted from one PDF page and its source metadata."""

    page_number: int
    text: str
    metadata: SourceMetadata


def extract_pdf(path: Path, metadata: SourceMetadata) -> tuple[ExtractedPage, ...]:
    """Extract non-empty PDF pages while preserving the source identifier."""
    if not path.is_file():
        raise DocumentExtractionError(f"Document does not exist: {path}")

    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise DocumentExtractionError(
            "PDF extraction requires the pinned pypdf dependency"
        ) from exc

    try:
        reader = PdfReader(str(path))
        pages: list[ExtractedPage] = []
        for page_number, page in enumerate(reader.pages, start=1):
            text = " ".join((page.extract_text() or "").split())
            if text:
                page_metadata = replace(metadata, page_or_section=f"Page {page_number}")
                pages.append(
                    ExtractedPage(
                        page_number=page_number,
                        text=text,
                        metadata=page_metadata,
                    )
                )
    except Exception as exc:
        raise DocumentExtractionError(f"Could not extract PDF: {path}") from exc

    if not pages:
        raise DocumentExtractionError(f"PDF contains no extractable text: {path}")
    return tuple(pages)
