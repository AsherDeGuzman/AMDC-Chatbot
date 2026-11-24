from datetime import date

import pytest

from backend.ingestion.chunking import DocumentChunk
from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType
from backend.retrieval.vector_store import ChromaVectorStore


def make_metadata(source_id: str, status: ApprovalStatus) -> SourceMetadata:
    return SourceMetadata(
        source_id=source_id,
        source_type=SourceType.WHO,
        title=f"Synthetic {source_id}",
        publisher_or_owner="Synthetic publisher",
        source_uri=f"fixture://{source_id}",
        page_or_section="Page 1",
        published_date=date(2025, 1, 1),
        effective_date=None,
        reviewed_date=None,
        version="1.0",
        approval_status=status,
        language="en",
        topic="synthetic",
    )


def test_search_returns_approved_chunks_only(tmp_path) -> None:
    pytest.importorskip("chromadb")
    store = ChromaVectorStore(tmp_path, collection_name="synthetic_approved_filter")
    chunks = (
        DocumentChunk(
            chunk_id="approved-1",
            text="Approved evidence",
            page_number=1,
            metadata=make_metadata("approved-source", ApprovalStatus.APPROVED),
        ),
        DocumentChunk(
            chunk_id="draft-1",
            text="Draft evidence",
            page_number=1,
            metadata=make_metadata("draft-source", ApprovalStatus.DRAFT),
        ),
    )

    store.add_chunks(chunks, [[1.0, 0.0], [1.0, 0.0]])
    results = store.search([1.0, 0.0], top_k=4)

    assert [result.chunk_id for result in results] == ["approved-1"]
    assert results[0].metadata.approval_status is ApprovalStatus.APPROVED
