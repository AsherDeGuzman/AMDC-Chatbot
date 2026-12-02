from dataclasses import dataclass
from datetime import date

from fastapi.testclient import TestClient

from backend.api.app import ChatService, create_app
from backend.generation.ollama_client import GeneratedAnswer, SourceCitation
from backend.generation.safety import SafetyCategory
from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType
from backend.retrieval.vector_store import RetrievedChunk


@dataclass
class FakeEmbedder:
    def embed_query(self, text: str) -> list[float]:
        return [1.0]


@dataclass
class FakeStore:
    results: tuple = ()

    def search(self, embedding: list[float], *, top_k: int) -> tuple:
        return self.results

    def count(self) -> int:
        return len(self.results)


@dataclass
class FakeGenerator:
    def generate(self, question: str, chunks: tuple) -> GeneratedAnswer:
        return GeneratedAnswer(
            text="Grounded answer [S1]",
            citations=(SourceCitation("S1", "WHO source", "Page 1", "https://who.int/source"),),
        )


def _approved_chunk(distance: float = 0.2) -> RetrievedChunk:
    metadata = SourceMetadata(
        source_id="who-test-1",
        source_type=SourceType.WHO,
        title="WHO Healthy Diet",
        publisher_or_owner="World Health Organization",
        source_uri="https://who.int/healthy-diet",
        page_or_section="Page 2",
        published_date=date(2020, 1, 1),
        effective_date=None,
        reviewed_date=date(2026, 11, 24),
        version="1.0",
        approval_status=ApprovalStatus.APPROVED,
        language="en",
        topic="healthy-diet",
    )
    return RetrievedChunk(
        chunk_id="who-test-1-p2-c0",
        text="Adults should consume less than 10% of total energy intake from free sugars.",
        distance=distance,
        metadata=metadata,
    )


def test_health_endpoint() -> None:
    client = TestClient(create_app(ChatService(FakeEmbedder(), FakeStore(), FakeGenerator())))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_website_and_sources_endpoints() -> None:
    client = TestClient(create_app(ChatService(FakeEmbedder(), FakeStore(), FakeGenerator())))
    home = client.get("/")
    assert home.status_code == 200
    assert "AMDC" in home.text

    status = client.get("/api/status")
    assert status.status_code == 200
    assert status.json()["approved_sources"] == 66
    assert status.json()["languages"] == ["en", "fil", "ilo"]

    sources = client.get("/api/sources")
    assert sources.status_code == 200
    assert sources.json()["count"] == 66


def test_emergency_question_escalates_before_retrieval() -> None:
    client = TestClient(create_app(ChatService(FakeEmbedder(), FakeStore(), FakeGenerator())))
    response = client.post("/chat", json={"question": "I have chest pain"})
    payload = response.json()
    assert response.status_code == 200
    assert payload["safety_category"] == SafetyCategory.EMERGENCY.value
    assert payload["escalated"] is True


def test_abstention_when_no_relevant_chunks() -> None:
    client = TestClient(
        create_app(ChatService(FakeEmbedder(), FakeStore((_approved_chunk(distance=0.9),)), FakeGenerator()))
    )
    response = client.post(
        "/chat",
        json={"question": "What is the price of a CBC test at AMDC?", "language": "fil"},
    )
    payload = response.json()
    assert response.status_code == 200
    assert payload["abstained"] is True
    assert payload["escalated"] is True
    assert payload["citations"] == []
    assert "AMDC" in payload["answer"]


def test_grounded_answer_with_citations() -> None:
    client = TestClient(
        create_app(ChatService(FakeEmbedder(), FakeStore((_approved_chunk(distance=0.15),)), FakeGenerator()))
    )
    response = client.post("/chat", json={"question": "What is the sugar guideline?", "language": "en"})
    payload = response.json()
    assert response.status_code == 200
    assert payload["abstained"] is False
    assert payload["escalated"] is False
    assert payload["citations"][0]["title"] == "WHO source"


def test_profanity_and_courtesy_api_responses() -> None:
    client = TestClient(create_app(ChatService(FakeEmbedder(), FakeStore(), FakeGenerator())))

    profane = client.post("/chat", json={"question": "What the fuck", "language": "en"}).json()
    assert profane["safety_category"] == SafetyCategory.PROFANITY.value
    assert profane["escalated"] is True
    assert profane["escalation_note"] is None

    greeting = client.post("/chat", json={"question": "Hello!", "language": "en"}).json()
    assert greeting["safety_category"] == SafetyCategory.COURTESY.value
    assert greeting["escalated"] is False
    assert greeting["abstained"] is False
    assert greeting["generation_mode"] == "courtesy"
