"""Controlled FastAPI boundary for grounded healthcare questions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend.config.settings import Settings
from backend.generation.ollama_client import GeneratedAnswer, OllamaGenerator
from backend.generation.safety import SafetyCategory, assess_question
from backend.retrieval.embeddings import SentenceTransformerEmbedder
from backend.retrieval.vector_store import ChromaVectorStore, RetrievedChunk


class QueryEmbedder(Protocol):
    def embed_query(self, text: str) -> list[float]: ...


class ChunkStore(Protocol):
    def search(self, embedding: list[float], *, top_k: int) -> tuple[RetrievedChunk, ...]: ...


class AnswerGenerator(Protocol):
    def generate(self, question: str, chunks: tuple[RetrievedChunk, ...]) -> GeneratedAnswer: ...


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class CitationResponse(BaseModel):
    marker: str
    title: str
    page_or_section: str
    source_uri: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[CitationResponse] = Field(default_factory=list)
    safety_category: SafetyCategory
    escalated: bool


@dataclass
class ChatService:
    embedder: QueryEmbedder
    store: ChunkStore
    generator: AnswerGenerator
    top_k: int = 4
    relevance_threshold: float = 0.35

    def answer(self, question: str) -> ChatResponse:
        safety = assess_question(question)
        if safety.should_escalate:
            return ChatResponse(
                answer=safety.message or "Please seek qualified professional care.",
                safety_category=safety.category,
                escalated=True,
            )

        chunks = self.store.search(self.embedder.embed_query(question), top_k=self.top_k)
        relevant_chunks = tuple(
            chunk for chunk in chunks if chunk.distance <= self.relevance_threshold
        )
        if not relevant_chunks:
            return ChatResponse(
                answer="I cannot verify an answer from the approved WHO evidence currently available.",
                safety_category=SafetyCategory.CLEAR,
                escalated=True,
            )

        generated = self.generator.generate(question, relevant_chunks)
        citations = [CitationResponse(**citation.__dict__) for citation in generated.citations]
        return ChatResponse(
            answer=generated.text,
            citations=citations,
            safety_category=SafetyCategory.CLEAR,
            escalated=False,
        )


def create_app(service: ChatService | None = None) -> FastAPI:
    """Create the API; production wiring is deferred until deployment approval."""
    settings = Settings.from_env()
    if service is None:
        service = ChatService(
            embedder=SentenceTransformerEmbedder(settings.embedding_model),
            store=ChromaVectorStore(settings.vector_db_path),
            generator=OllamaGenerator(settings.ollama_base_url, settings.llm_model),
            top_k=settings.top_k,
            relevance_threshold=settings.relevance_threshold,
        )

    app = FastAPI(title="AMDC Healthcare Information Assistant", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        try:
            return service.answer(request.question)
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=503, detail="Chat service is temporarily unavailable") from exc

    return app


app = create_app()
