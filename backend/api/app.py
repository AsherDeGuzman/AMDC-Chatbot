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
from urllib.parse import quote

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
from backend.ingestion.metadata import SourceType
from backend.retrieval.embeddings import SentenceTransformerEmbedder
from backend.retrieval.query_normalization import (
    extract_amdc_terms,
    extract_content_terms_query,
    is_logistics_or_clinic_query,
    is_unpublished_operational_query,
    normalize_retrieval_query,
)
from backend.retrieval.vector_store import ChromaVectorStore, RetrievedChunk

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPOSITORY_ROOT / "frontend"
DEFAULT_AMDC_MANIFEST_PATH = REPOSITORY_ROOT / "data" / "amdc" / "pdfs" / "manifest.json"
DEFAULT_AMDC_WEBSITE_MANIFEST_PATH = REPOSITORY_ROOT / "amdc-website-pdfs" / "manifest.json"
DEFAULT_MANIFEST_PATH = REPOSITORY_ROOT / "data" / "who" / "pdfs" / "manifest.json"
DEFAULT_MANIFEST_PATHS: tuple[Path, ...] = (
    DEFAULT_AMDC_MANIFEST_PATH,
    DEFAULT_AMDC_WEBSITE_MANIFEST_PATH,
    DEFAULT_MANIFEST_PATH,
)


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
    source_id: str = ""
    filename: str = ""
    pdf_url: str = ""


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


@dataclass(frozen=True)
class _ApprovedPdfCatalog:
    sources: list[dict[str, str]]
    by_source_id: dict[str, tuple[str, Path]]
    by_filename: dict[str, Path]


def _resolve_approved_pdf_path(corpus_dir: Path, raw_filename: str) -> tuple[str, Path] | None:
    filename = raw_filename.strip()
    if not filename or Path(filename).name != filename or not filename.lower().endswith(".pdf"):
        return None
    corpus_root = corpus_dir.resolve()
    candidate = (corpus_root / filename).resolve()
    if not candidate.is_relative_to(corpus_root) or not candidate.is_file():
        return None
    return filename, candidate


def _load_approved_pdf_catalog(
    manifest_paths: Path | tuple[Path, ...] = DEFAULT_MANIFEST_PATHS,
) -> _ApprovedPdfCatalog:
    paths = (manifest_paths,) if isinstance(manifest_paths, Path) else manifest_paths
    approved: list[dict[str, str]] = []
    by_source_id: dict[str, tuple[str, Path]] = {}
    by_filename: dict[str, Path] = {}

    for manifest_path in paths:
        if not manifest_path.is_file():
            continue
        try:
            entries = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(entries, list):
            continue

        for entry in entries:
            if not isinstance(entry, dict) or entry.get("approval_status") != "approved":
                continue
            source_id = str(entry.get("source_id", ""))
            raw_filename = str(entry.get("filename", "")).strip()
            resolved = _resolve_approved_pdf_path(manifest_path.parent, raw_filename)
            filename = resolved[0] if resolved is not None else raw_filename
            pdf_url = f"/api/pdfs/{quote(filename)}" if resolved is not None else ""
            if resolved is not None:
                if source_id:
                    by_source_id[source_id] = resolved
                by_filename[filename] = resolved[1]

            approved.append(
                {
                    "source_id": source_id,
                    "filename": filename,
                    "pdf_url": pdf_url,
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
    return _ApprovedPdfCatalog(
        sources=approved,
        by_source_id=by_source_id,
        by_filename=by_filename,
    )


def _load_approved_sources(
    manifest_paths: Path | tuple[Path, ...] = DEFAULT_MANIFEST_PATHS,
) -> list[dict[str, str]]:
    return _load_approved_pdf_catalog(manifest_paths).sources


@dataclass
class ChatService:
    embedder: QueryEmbedder
    store: ChunkStore
    generator: AnswerGenerator
    top_k: int = 4
    relevance_threshold: float = 0.45
    max_cache_entries: int = 128
    manifest_paths: Path | tuple[Path, ...] = DEFAULT_MANIFEST_PATHS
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

        retrieval_query = normalize_retrieval_query(question)
        query_embedding = self.embedder.embed_query(retrieval_query)
        search_params = inspect.signature(self.store.search).parameters

        def _search_store(
            emb: list[float], text: str
        ) -> tuple[RetrievedChunk, ...]:
            if "query_text" in search_params:
                return self.store.search(
                    emb,
                    top_k=max(self.top_k, 8),
                    query_text=text,
                )  # type: ignore[call-arg]
            return self.store.search(emb, top_k=self.top_k)

        is_logistics = is_logistics_or_clinic_query(question)
        is_unpublished = is_unpublished_operational_query(question)
        who_threshold = (
            min(self.relevance_threshold, 0.35)
            if is_logistics
            else self.relevance_threshold
        )
        amdc_threshold = (
            min(self.relevance_threshold, 0.35)
            if is_unpublished
            else self.relevance_threshold
        )

        def _filter_relevant(
            candidates: tuple[RetrievedChunk, ...], query_for_terms: str
        ) -> tuple[RetrievedChunk, ...]:
            amdc_terms = extract_amdc_terms(query_for_terms) if not is_unpublished else []
            specific_amdc_terms = [t for t in amdc_terms if t != "amdc"]
            amdc_rescue_ceiling = min(self.relevance_threshold + 0.21, 0.66)

            def _amdc_lexical_match(chunk: RetrievedChunk) -> bool:
                if (
                    is_unpublished
                    or chunk.metadata.source_type is not SourceType.AMDC
                    or not specific_amdc_terms
                    or chunk.distance > amdc_rescue_ceiling
                ):
                    return False
                text_lower = chunk.text.casefold()
                hits = sum(1 for term in specific_amdc_terms if term in text_lower)
                required = (
                    len(specific_amdc_terms)
                    if len(specific_amdc_terms) <= 2
                    else max(2, (len(specific_amdc_terms) + 1) // 2)
                )
                return hits >= required

            selected: list[RetrievedChunk] = []
            for chunk in candidates:
                thresh = (
                    amdc_threshold
                    if chunk.metadata.source_type is SourceType.AMDC
                    else who_threshold
                )
                if chunk.distance <= thresh or _amdc_lexical_match(chunk):
                    selected.append(chunk)
            if selected or is_unpublished or is_logistics:
                return tuple(selected)

            # Lexical-backed rescue for short/symptom/acronym WHO queries whose
            # dense cosine distance is moderately high (up to +0.11 above threshold)
            # despite verbatim clinical term overlap in the retrieved chunk/title.
            query_terms = [
                tok
                for tok in extract_content_terms_query(query_for_terms).split()
                if len(tok) >= 4
            ]
            if not query_terms:
                return ()
            rescue_ceiling = min(who_threshold + 0.11, 0.56)
            rescued: list[RetrievedChunk] = []
            for chunk in candidates:
                if chunk.distance > rescue_ceiling:
                    continue
                haystack = f"{chunk.metadata.title} {chunk.metadata.topic} {chunk.text}".casefold()
                hits = sum(1 for term in query_terms if term in haystack)
                required = len(query_terms) if len(query_terms) <= 2 else max(2, (len(query_terms) + 1) // 2)
                if hits >= required:
                    rescued.append(chunk)
            return tuple(rescued)

        chunks = _search_store(query_embedding, retrieval_query)
        relevant_chunks = _filter_relevant(chunks, retrieval_query)

        if not relevant_chunks:
            fallback_query = extract_content_terms_query(question)
            if fallback_query and fallback_query.casefold() != retrieval_query.casefold():
                fallback_embedding = self.embedder.embed_query(fallback_query)
                fallback_chunks = _search_store(fallback_embedding, fallback_query)
                fallback_relevant = _filter_relevant(fallback_chunks, fallback_query)
                if fallback_relevant:
                    query_embedding = fallback_embedding
                    relevant_chunks = fallback_relevant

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
        pdf_catalog = _load_approved_pdf_catalog(self.manifest_paths)
        citations: list[CitationResponse] = []
        for citation in generated.citations:
            data = dict(citation.__dict__)
            source_id = str(data.get("source_id", "") or "")
            filename = str(data.get("filename", "") or "")
            pdf_url = str(data.get("pdf_url", "") or "")

            resolved = pdf_catalog.by_source_id.get(source_id) if source_id else None
            if resolved is not None:
                resolved_filename, _ = resolved
                if not filename:
                    filename = resolved_filename
                if not pdf_url:
                    pdf_url = f"/api/pdfs/{quote(resolved_filename)}"
            elif filename and not pdf_url and filename in pdf_catalog.by_filename:
                pdf_url = f"/api/pdfs/{quote(filename)}"

            data["source_id"] = source_id
            data["filename"] = filename
            data["pdf_url"] = pdf_url
            citations.append(CitationResponse(**data))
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
    manifest_path: Path | tuple[Path, ...] = DEFAULT_MANIFEST_PATHS,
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
            manifest_paths=manifest_path,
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

    @app.get("/api/pdfs/{filename}")
    def serve_approved_pdf(filename: str):
        if Path(filename).name != filename or not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=404, detail="Approved PDF not found")
        catalog = _load_approved_pdf_catalog(manifest_path)
        pdf_path = catalog.by_filename.get(filename)
        if pdf_path is None or not pdf_path.is_file():
            raise HTTPException(status_code=404, detail="Approved PDF not found")
        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            filename=filename,
            content_disposition_type="inline",
        )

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
