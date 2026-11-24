from datetime import date
from pathlib import Path

import pytest

from backend.ingestion.chunking import ChunkingError, chunk_pages
from backend.ingestion.extractor import ExtractedPage, extract_pdf
from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType


def make_metadata() -> SourceMetadata:
    return SourceMetadata(
        source_id="synthetic-source-001",
        source_type=SourceType.WHO,
        title="Synthetic source",
        publisher_or_owner="Synthetic publisher",
        source_uri="fixture://synthetic-source-001",
        page_or_section="Section",
        published_date=date(2025, 1, 1),
        effective_date=None,
        reviewed_date=None,
        version="1.0",
        approval_status=ApprovalStatus.DRAFT,
        language="en",
        topic="synthetic",
    )


def test_chunk_pages_preserves_page_and_source_metadata() -> None:
    pages = (
        ExtractedPage(
            page_number=2,
            text="First paragraph.\n\nSecond paragraph with supporting context.",
            metadata=make_metadata(),
        ),
    )

    chunks = chunk_pages(pages, chunk_size=35, overlap=5)

    assert chunks
    assert all(len(chunk.text) <= 35 for chunk in chunks)
    assert all(chunk.page_number == 2 for chunk in chunks)
    assert all(chunk.metadata.source_id == "synthetic-source-001" for chunk in chunks)
    assert all(chunk.metadata.approval_status is ApprovalStatus.DRAFT for chunk in chunks)


def test_chunk_pages_rejects_invalid_overlap() -> None:
    with pytest.raises(ChunkingError, match="overlap"):
        chunk_pages((), chunk_size=10, overlap=10)


def test_extract_pdf_preserves_page_metadata() -> None:
    pytest.importorskip("pypdf")
    repository_root = Path(__file__).parents[2]
    pdf_path = repository_root / "data" / "who" / "pdfs" / "who-healthy-diet.pdf"

    pages = extract_pdf(pdf_path, make_metadata())

    assert pages
    assert pages[0].page_number == 1
    assert pages[0].text
    assert pages[0].metadata.source_id == "synthetic-source-001"
    assert pages[0].metadata.page_or_section == "Page 1"
