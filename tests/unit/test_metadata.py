from datetime import date

import pytest

from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType


def make_metadata(status: ApprovalStatus = ApprovalStatus.APPROVED) -> SourceMetadata:
    return SourceMetadata(
        source_id="synthetic-who-001",
        source_type=SourceType.WHO,
        title="Synthetic WHO Health Education Fact Sheet",
        publisher_or_owner="WHO (synthetic fixture)",
        source_uri="fixture://synthetic-who-001",
        page_or_section="Section: Example",
        published_date=date(2025, 1, 1),
        effective_date=date(2025, 1, 1),
        reviewed_date=date(2025, 1, 2),
        version="1.0",
        approval_status=status,
        language="en",
        topic="synthetic-health-education",
    )


def test_approved_source_is_retrievable() -> None:
    assert make_metadata().is_currently_retrievable()


@pytest.mark.parametrize("status", [ApprovalStatus.DRAFT, ApprovalStatus.EXPIRED, ApprovalStatus.WITHDRAWN])
def test_non_approved_source_is_not_retrievable(status: ApprovalStatus) -> None:
    assert not make_metadata(status).is_currently_retrievable()


def test_empty_required_metadata_is_rejected() -> None:
    with pytest.raises(ValueError, match="title"):
        SourceMetadata(
            source_id="source-1",
            source_type=SourceType.WHO,
            title="",
            publisher_or_owner="WHO",
            source_uri="fixture://source-1",
            page_or_section="Section",
            published_date=None,
            effective_date=None,
            reviewed_date=None,
            version="1.0",
            approval_status=ApprovalStatus.DRAFT,
            language="en",
            topic="health",
        )
