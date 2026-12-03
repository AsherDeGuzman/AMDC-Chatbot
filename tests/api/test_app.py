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
    assert "/static/assets/amdc-logo.png" in home.text
    assert "/static/assets/amdc-bot-avatar.png" in home.text

    logo = client.get("/static/assets/amdc-logo.png")
    assert logo.status_code == 200
    assert logo.headers["content-type"].startswith("image/png")

    avatar = client.get("/static/assets/amdc-bot-avatar.png")
    assert avatar.status_code == 200
    assert avatar.headers["content-type"].startswith("image/png")

    status = client.get("/api/status")
    assert status.status_code == 200
    assert status.json()["approved_sources"] == 128
    assert status.json()["languages"] == ["en", "fil", "ilo"]

    sources = client.get("/api/sources")
    assert sources.status_code == 200
    assert sources.json()["count"] == 128
    source_ids = [src["source_id"] for src in sources.json()["sources"]]
    filenames = [src["filename"] for src in sources.json()["sources"]]
    assert len(set(source_ids)) == 128
    assert len(set(filenames)) == 128
    assert "amdc-official-website-information-pdf" in source_ids
    assert "amdc-overview-about-and-locations-pdf" in source_ids
    assert "amdc-careers-and-recruitment-pdf" in source_ids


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


def test_citations_and_sources_expose_pdf_filename_and_inline_pdf_route() -> None:
    @dataclass
    class ManifestBackedGenerator:
        def generate(self, question: str, chunks: tuple) -> GeneratedAnswer:
            return GeneratedAnswer(
                text="WHO recommends reducing free sugars [S1].",
                citations=(
                    SourceCitation(
                        marker="S1",
                        title="Guideline: sugars intake for adults and children",
                        page_or_section="Page 4",
                        source_uri="https://iris.who.int/handle/10665/149782",
                        source_id="who-sugars-intake-2015-pdf",
                    ),
                    SourceCitation(
                        marker="S2",
                        title="Assumption Medical Diagnostic Center, Inc. (AMDC) Official Website Information",
                        page_or_section="Page 1",
                        source_uri="https://amdc.com.ph",
                        source_id="amdc-official-website-information-pdf",
                    ),
                    SourceCitation(
                        marker="S3",
                        title="AMDC Cardiology Services",
                        page_or_section="Page 1",
                        source_uri="https://amdc.com.ph/services/cardiology/",
                        source_id="amdc-cardiology-services-pdf",
                    ),
                ),
            )

    client = TestClient(
        create_app(
            ChatService(
                FakeEmbedder(),
                FakeStore((_approved_chunk(distance=0.15),)),
                ManifestBackedGenerator(),
            )
        )
    )

    chat_res = client.post(
        "/chat",
        json={"question": "What is the sugar guideline?", "language": "en"},
    )
    assert chat_res.status_code == 200
    citations = chat_res.json()["citations"]
    assert len(citations) == 3

    assert citations[0]["filename"] == "who-sugars-intake-adults-children.pdf"
    assert citations[0]["pdf_url"] == "/api/pdfs/who-sugars-intake-adults-children.pdf"
    assert citations[1]["filename"] == "amdc-official-website-information.pdf"
    assert citations[1]["pdf_url"] == "/api/pdfs/amdc-official-website-information.pdf"
    assert citations[2]["filename"] == "04-amdc-cardiology-services.pdf"
    assert citations[2]["pdf_url"] == "/api/pdfs/04-amdc-cardiology-services.pdf"

    for cit in citations:
        pdf_res = client.get(cit["pdf_url"])
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.headers["content-disposition"].startswith("inline;")
        assert pdf_res.content.startswith(b"%PDF-")

    sources_res = client.get("/api/sources")
    assert sources_res.status_code == 200
    sources_list = sources_res.json()["sources"]
    assert all(src["filename"].endswith(".pdf") for src in sources_list)
    assert all(src["pdf_url"] == f"/api/pdfs/{src['filename']}" for src in sources_list)

    # Disallow missing files, non-PDF files, and path traversal
    assert client.get("/api/pdfs/does-not-exist.pdf").status_code == 404
    assert client.get("/api/pdfs/manifest.json").status_code == 404
    assert client.get("/api/pdfs/..%2Fmanifest.json").status_code == 404
