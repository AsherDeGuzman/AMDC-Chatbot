"""Provenance metadata shared by ingestion, retrieval, and citations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class SourceType(StrEnum):
    WHO = "who"
    AMDC = "amdc"
    OTHER_APPROVED_SOURCE = "other-approved-source"


class ApprovalStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    EXPIRED = "expired"
    WITHDRAWN = "withdrawn"


@dataclass(frozen=True)
class SourceMetadata:
    """Required provenance for every indexed document or chunk."""

    source_id: str
    source_type: SourceType
    title: str
    publisher_or_owner: str
    source_uri: str
    page_or_section: str
    published_date: date | None
    effective_date: date | None
    reviewed_date: date | None
    version: str
    approval_status: ApprovalStatus
    language: str
    topic: str

    def __post_init__(self) -> None:
        required_text = {
            "source_id": self.source_id,
            "title": self.title,
            "publisher_or_owner": self.publisher_or_owner,
            "source_uri": self.source_uri,
            "version": self.version,
            "language": self.language,
            "topic": self.topic,
        }
        missing = [field for field, value in required_text.items() if not value.strip()]
        if missing:
            raise ValueError(f"Required metadata is empty: {', '.join(missing)}")

    def is_currently_retrievable(self) -> bool:
        """Only approved, non-expired, non-withdrawn sources may support answers."""
        return self.approval_status is ApprovalStatus.APPROVED

    def to_storage_dict(self) -> dict[str, str]:
        """Return primitive metadata values accepted by vector stores."""
        return {
            "source_id": self.source_id,
            "source_type": self.source_type.value,
            "title": self.title,
            "publisher_or_owner": self.publisher_or_owner,
            "source_uri": self.source_uri,
            "page_or_section": self.page_or_section,
            "published_date": self.published_date.isoformat() if self.published_date else "",
            "effective_date": self.effective_date.isoformat() if self.effective_date else "",
            "reviewed_date": self.reviewed_date.isoformat() if self.reviewed_date else "",
            "version": self.version,
            "approval_status": self.approval_status.value,
            "language": self.language,
            "topic": self.topic,
        }
