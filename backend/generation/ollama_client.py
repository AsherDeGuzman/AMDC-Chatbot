"""Ollama generation adapter that never supplies facts without evidence."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from backend.retrieval.vector_store import RetrievedChunk

from .prompt import build_grounded_prompt


class GenerationError(RuntimeError):
    """Raised when Ollama cannot produce a grounded answer."""


@dataclass(frozen=True)
class SourceCitation:
    """Citation data taken directly from a retrieved chunk."""

    marker: str
    title: str
    page_or_section: str
    source_uri: str


@dataclass(frozen=True)
class GeneratedAnswer:
    """Model text paired with citations controlled by the backend."""

    text: str
    citations: tuple[SourceCitation, ...]


class OllamaGenerator:
    """Generate from a local Ollama endpoint with an explicit timeout."""

    def __init__(self, base_url: str, model: str, timeout_seconds: float = 60.0) -> None:
        if not base_url.strip() or not model.strip():
            raise ValueError("base_url and model must not be empty")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def generate(self, question: str, chunks: tuple[RetrievedChunk, ...]) -> GeneratedAnswer:
        prompt = build_grounded_prompt(question, chunks)
        try:
            response = httpx.post(
                f"{self.base_url}/api/generate",
                json={"model": self.model, "prompt": prompt, "stream": False},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
            text = payload.get("response")
            if not isinstance(text, str) or not text.strip():
                raise GenerationError("Ollama returned no answer text")
        except GenerationError:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise GenerationError("Ollama generation failed") from exc

        citations = tuple(
            SourceCitation(
                marker=f"S{index}",
                title=chunk.metadata.title,
                page_or_section=chunk.metadata.page_or_section,
                source_uri=chunk.metadata.source_uri,
            )
            for index, chunk in enumerate(chunks, start=1)
        )
        return GeneratedAnswer(text=text.strip(), citations=citations)
