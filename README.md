# AMDC Healthcare Chatbot

Source-grounded healthcare information and patient-education RAG prototype for Assumption Medical Diagnostic Center Inc. (AMDC).

This repository follows [the project manual](AMDC_AI_Copilot_Project_Manual.pdf). The initial scope is general health education from approved WHO material. AMDC operational content must not be added until it has an authorized owner, review status, effective version, and permission for use.

## Current status

Phase 1 ingestion, approved-source retrieval, grounded generation, safety routing, and the FastAPI boundary are implemented. Twenty-four official WHO health-education and public-health PDFs are approved for the prototype corpus in `data/who/pdfs/`. AMDC-specific content and production deployment controls are not yet implemented. No real patient data, private AMDC documents, API keys, or credentials belong in this repository.

## Project layout

```text
backend/
  api/          FastAPI endpoints (future phase)
  config/       Environment-driven settings
  generation/   Grounded LLM responses (future phase)
  ingestion/    Extraction, cleaning, and chunking (future phase)
  retrieval/    Embeddings, indexing, and search (future phase)
data/
  who/          Approved public WHO documents only
  amdc/         Controlled AMDC documents, never unreviewed content
docs/            Governance and decision records
tests/           Unit, retrieval, safety, and fixture tests
vector_db/       Local generated index, ignored by git
```

## Setup

1. Use Python 3.11 or newer and create a virtual environment.
2. Install dependencies with `uv pip install --python .venv\\Scripts\\python.exe -r requirements.txt`.
3. Copy `.env.example` to `.env` and review every value.
4. Install and start Ollama only after selecting and reviewing an approved local model.
5. Run `pytest` before adding source documents.
6. Build the local WHO index with `python scripts/build_who_index.py`.

The index is local developer data under `vector_db/` and is ignored by git. Retrieval always filters for `approval_status=approved`. The prototype requires a locally running Ollama server and the configured model before `/chat` can generate an answer.

The current environment did not provide a Python executable, so automated Python test execution is pending environment setup.

## Safety boundary

The chatbot is not a diagnostic, treatment, prescription, laboratory-result interpretation, or emergency-response system. Answers must be grounded in retrieved approved evidence, cite the actual source metadata, and clearly defer when evidence is missing, stale, conflicting, or individualized.
