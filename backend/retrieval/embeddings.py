"""Embedding model boundary used consistently for indexing and querying."""

from __future__ import annotations

from collections.abc import Sequence


class EmbeddingError(RuntimeError):
    """Raised when the configured embedding model cannot encode text."""


class SentenceTransformerEmbedder:
    """Lazy sentence-transformers adapter with local-cache fast path and warmup."""

    def __init__(self, model_name: str) -> None:
        if not model_name.strip():
            raise ValueError("model_name must not be empty")
        self.model_name = model_name
        self._model = None

    def _loaded_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise EmbeddingError(
                    "Embedding generation requires the pinned sentence-transformers dependency"
                ) from exc
            try:
                self._model = SentenceTransformer(self.model_name, local_files_only=True)
            except Exception:
                try:
                    self._model = SentenceTransformer(self.model_name)
                except Exception as exc:
                    raise EmbeddingError(
                        f"Could not load embedding model: {self.model_name}"
                    ) from exc
        return self._model

    def warmup(self) -> None:
        """Load the model into memory and compile inference kernels at startup."""
        self.embed_query("health information warmup")

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            vectors = self._loaded_model().encode(
                list(texts),
                batch_size=64,
                show_progress_bar=False,
                normalize_embeddings=True,
            )
            return vectors.tolist()
        except Exception as exc:
            raise EmbeddingError("Could not embed documents") from exc

    def embed_query(self, text: str) -> list[float]:
        if not text.strip():
            raise ValueError("Query text must not be empty")
        vectors = self.embed_documents([text])
        return vectors[0]
