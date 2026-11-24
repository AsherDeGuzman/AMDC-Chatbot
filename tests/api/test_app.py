from dataclasses import dataclass

from fastapi.testclient import TestClient

from backend.api.app import ChatService, create_app
from backend.generation.ollama_client import GeneratedAnswer, SourceCitation
from backend.generation.safety import SafetyCategory


@dataclass
class FakeEmbedder:
    def embed_query(self, text: str) -> list[float]:
        return [1.0]


@dataclass
class FakeStore:
    results: tuple = ()

    def search(self, embedding: list[float], *, top_k: int) -> tuple:
        return self.results


@dataclass
class FakeGenerator:
    def generate(self, question: str, chunks: tuple) -> GeneratedAnswer:
        return GeneratedAnswer(
            text="Grounded answer [S1]",
            citations=(SourceCitation("S1", "WHO source", "Page 1", "https://who.int/source"),),
        )


def test_health_endpoint() -> None:
    client = TestClient(create_app(ChatService(FakeEmbedder(), FakeStore(), FakeGenerator())))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_emergency_question_escalates_before_retrieval() -> None:
    client = TestClient(create_app(ChatService(FakeEmbedder(), FakeStore(), FakeGenerator())))
    response = client.post("/chat", json={"question": "I have chest pain"})
    payload = response.json()
    assert response.status_code == 200
    assert payload["safety_category"] == SafetyCategory.EMERGENCY.value
    assert payload["escalated"] is True
