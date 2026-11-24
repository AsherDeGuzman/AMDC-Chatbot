# Decision 0001: Phase 0 Foundation

- **Date:** 2026-11-24
- **Decision:** Establish a Python package with environment-driven settings and a shared provenance metadata model before implementing retrieval.
- **Context:** The repository initially contained only the project manual. The manual requires incremental development, source traceability, configuration outside code, and tests using synthetic data.
- **Chosen option:** Use standard-library dataclasses and enums for the initial metadata contract; reserve ChromaDB, embeddings, Ollama, and FastAPI for later phases.
- **Reason:** This creates a testable, dependency-light contract for document governance without pretending that approved source content or runtime hardware has been selected.
- **Risks and trade-offs:** Metadata validation is intentionally small and will need extension when ingestion and vector indexing are implemented. The configured model names are placeholders requiring hardware and quality evaluation.
- **Approver:** Pending AMDC project owner
- **Review date:** Before Phase 1 source ingestion
