from datetime import date

from backend.generation.prompt import build_grounded_prompt
from backend.retrieval.vector_store import RetrievedChunk
from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType


def test_prompt_contains_only_retrieved_citation_metadata() -> None:
    metadata = SourceMetadata(
        source_id="source-1",
        source_type=SourceType.WHO,
        title="Approved source",
        publisher_or_owner="WHO",
        source_uri="https://example.test/source-1",
        page_or_section="Page 2",
        published_date=date(2025, 1, 1),
        effective_date=None,
        reviewed_date=date(2026, 1, 1),
        version="1.0",
        approval_status=ApprovalStatus.APPROVED,
        language="en",
        topic="health",
    )
    chunk = RetrievedChunk("chunk-1", "Evidence text", 0.1, metadata)

    prompt = build_grounded_prompt("What is this?", (chunk,))

    assert "Evidence text" in prompt
    assert "Approved source" in prompt
    assert "https://example.test/source-1" in prompt
    assert "Do not diagnose" in prompt
