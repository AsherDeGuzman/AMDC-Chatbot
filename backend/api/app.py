"""Controlled FastAPI boundary for grounded healthcare questions and web UI."""

from __future__ import annotations

import inspect
import json
import time
from collections import OrderedDict, defaultdict, deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config.settings import Settings
from backend.generation.extractive import ExtractiveGroundedGenerator, HybridGenerator
from backend.generation.ollama_client import GeneratedAnswer, OllamaGenerator
from backend.generation.safety import (
    SUPPORTED_LANGUAGES,
    SafetyCategory,
    assess_question,
    get_abstention_message,
    get_escalation_note,
)
from backend.retrieval.embeddings import SentenceTransformerEmbedder
from backend.retrieval.vector_store import ChromaVectorStore, RetrievedChunk

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPOSITORY_ROOT / "frontend"
DEFAULT_MANIFEST_PATH = REPOSITORY_ROOT / "data" / "who" / "pdfs" / "manifest.json"


class QueryEmbedder(Protocol):
    def embed_query(self, text: str) -> list[float]: ...


class ChunkStore(Protocol):
    def search(self, embedding: list[float], *, top_k: int) -> tuple[RetrievedChunk, ...]: ...


class AnswerGenerator(Protocol):
    def generate(self, question: str, chunks: tuple[RetrievedChunk, ...]) -> GeneratedAnswer: ...


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    language: Literal["en", "fil", "ilo"] = "en"


class CitationResponse(BaseModel):
    marker: str
    title: str
    page_or_section: str
    source_uri: str
    excerpt: str = ""
    version: str = ""
    published_date: str = ""
    publisher: str = ""
    distance: float = 0.0


class ChatResponse(BaseModel):
    answer: str
    citations: list[CitationResponse] = Field(default_factory=list)
    safety_category: SafetyCategory
    escalated: bool
    abstained: bool = False
    language: str = "en"
    generation_mode: str = "extractive"
    escalation_note: str | None = None


class _SlidingWindowRateLimiter:
    """In-memory per-IP sliding window rate limiter for public chat traffic."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, client_key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        timestamps = self._hits[client_key]
        while timestamps and timestamps[0] < cutoff:
            timestamps.popleft()
        if len(timestamps) >= self.max_requests:
            return False
        timestamps.append(now)
        return True


def _load_approved_sources(manifest_path: Path = DEFAULT_MANIFEST_PATH) -> list[dict[str, str]]:
    if not manifest_path.is_file():
        return []
    try:
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(entries, list):
        return []

    approved: list[dict[str, str]] = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("approval_status") != "approved":
            continue
        approved.append(
            {
                "source_id": str(entry.get("source_id", "")),
                "title": str(entry.get("title", "")),
                "publisher_or_owner": str(entry.get("publisher_or_owner", "")),
                "topic": str(entry.get("topic", "")),
                "version": str(entry.get("version", "")),
                "published_date": str(entry.get("published_date") or ""),
                "reviewed_date": str(entry.get("reviewed_date") or ""),
                "approval_status": str(entry.get("approval_status", "")),
                "language": str(entry.get("language", "en")),
                "source_uri": str(entry.get("source_uri", "")),
            }
        )
    return approved


@dataclass
class ChatService:
    embedder: QueryEmbedder
    store: ChunkStore
    generator: AnswerGenerator
    top_k: int = 4
    relevance_threshold: float = 0.35
    max_cache_entries: int = 128
    _response_cache: OrderedDict[tuple[str, str], ChatResponse] = field(
        default_factory=OrderedDict,
        init=False,
        repr=False,
    )

    def _generate_with_context(
        self,
        question: str,
        chunks: tuple[RetrievedChunk, ...],
        language: str,
        query_embedding: list[float],
    ) -> GeneratedAnswer:
        params = inspect.signature(self.generator.generate).parameters
        kwargs: dict[str, object] = {}
        if "language" in params:
            kwargs["language"] = language
        if "query_embedding" in params:
            kwargs["query_embedding"] = query_embedding
        return self.generator.generate(question, chunks, **kwargs)  # type: ignore[arg-type]

    def answer(self, question: str, language: str = "en") -> ChatResponse:
        safety = assess_question(question, language=language)
        if safety.should_escalate or safety.message is not None:
            escalation_categories = {
                SafetyCategory.EMERGENCY,
                SafetyCategory.INDIVIDUAL_RESULT,
                SafetyCategory.DIAGNOSIS_OR_TREATMENT,
                SafetyCategory.OUT_OF_SCOPE,
            }
            return ChatResponse(
                answer=safety.message or "Please seek qualified professional care.",
                safety_category=safety.category,
                escalated=safety.should_escalate,
                abstained=False,
                language=language,
                generation_mode="safety-gate" if safety.should_escalate else "courtesy",
                escalation_note=(
                    get_escalation_note(language)
                    if safety.category in escalation_categories
                    else None
                ),
            )

        cache_key = (question.strip().casefold(), language)
        cached = self._response_cache.get(cache_key)
        if cached is not None:
            self._response_cache.move_to_end(cache_key)
            return cached

        query_embedding = self.embedder.embed_query(question)
        search_params = inspect.signature(self.store.search).parameters
        if "query_text" in search_params:
            chunks = self.store.search(
                query_embedding,
                top_k=max(self.top_k, 6),
                query_text=question,
            )  # type: ignore[call-arg]
        else:
            chunks = self.store.search(query_embedding, top_k=self.top_k)

        relevant_chunks = tuple(
            chunk for chunk in chunks if chunk.distance <= self.relevance_threshold
        )
        if not relevant_chunks:
            response = ChatResponse(
                answer=get_abstention_message(language),
                safety_category=SafetyCategory.CLEAR,
                escalated=True,
                abstained=True,
                language=language,
                generation_mode="abstention",
                escalation_note=get_escalation_note(language),
            )
            self._store_cache(cache_key, response)
            return response

        generated = self._generate_with_context(
            question, relevant_chunks, language, query_embedding
        )
        citations = [CitationResponse(**citation.__dict__) for citation in generated.citations]
        response = ChatResponse(
            answer=generated.text,
            citations=citations,
            safety_category=SafetyCategory.CLEAR,
            escalated=False,
            abstained=False,
            language=language,
            generation_mode=getattr(generated, "generation_mode", "extractive"),
        )
        self._store_cache(cache_key, response)
        return response

    def _store_cache(self, key: tuple[str, str], response: ChatResponse) -> None:
        if self.max_cache_entries <= 0:
            return
        self._response_cache[key] = response
        self._response_cache.move_to_end(key)
        while len(self._response_cache) > self.max_cache_entries:
            self._response_cache.popitem(last=False)


def create_app(
    service: ChatService | None = None,
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    frontend_dir: Path = FRONTEND_DIR,
) -> FastAPI:
    """Create the API and serve the AMDC healthcare chat website."""
    settings = Settings.from_env()
    should_warmup = service is None
    if service is None:
        embedder = SentenceTransformerEmbedder(settings.embedding_model)
        store = ChromaVectorStore(settings.vector_db_path)
        generator = HybridGenerator(
            ollama=OllamaGenerator(settings.ollama_base_url, settings.llm_model),
            extractive=ExtractiveGroundedGenerator(embedder=embedder),
            mode=settings.generation_mode,
        )
        service = ChatService(
            embedder=embedder,
            store=store,
            generator=generator,
            top_k=settings.top_k,
            relevance_threshold=settings.relevance_threshold,
        )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if should_warmup:
            for component in (service.embedder, service.store, service.generator):
                warmup_fn = getattr(component, "warmup", None)
                if callable(warmup_fn):
                    try:
                        warmup_fn()
                    except Exception:
                        pass
        yield

    app = FastAPI(
        title="AMDC Healthcare Information Assistant",
        version="0.2.0",
        lifespan=lifespan,
    )
    rate_limiter = _SlidingWindowRateLimiter(max_requests=60, window_seconds=60)

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/status")
    def status() -> dict[str, object]:
        indexed_chunks = 0
        count_fn = getattr(service.store, "count", None)
        if callable(count_fn):
            try:
                indexed_chunks = int(count_fn())
            except Exception:
                indexed_chunks = 0
        sources = _load_approved_sources(manifest_path)
        return {
            "status": "ok",
            "indexed_chunks": indexed_chunks,
            "approved_sources": len(sources),
            "generation_mode": settings.generation_mode,
            "languages": list(SUPPORTED_LANGUAGES),
        }

    @app.get("/api/sources")
    def list_sources() -> dict[str, object]:
        sources = _load_approved_sources(manifest_path)
        return {"count": len(sources), "sources": sources}

    @app.post("/chat", response_model=ChatResponse)
    def chat(request_body: ChatRequest, request: Request) -> ChatResponse:
        client_ip = request.client.host if request.client else "unknown"
        if not rate_limiter.allow(client_ip):
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please wait a moment before sending another question.",
            )
        try:
            return service.answer(request_body.question, language=request_body.language)
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=503, detail="Chat service is temporarily unavailable") from exc

    if frontend_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index():
            index_file = frontend_dir / "index.html"
            if not index_file.is_file():
                return JSONResponse(status_code=404, content={"detail": "Frontend not found"})
            return FileResponse(index_file)

    return app


app = create_app()
