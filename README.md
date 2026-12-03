# AMDC Healthcare Chatbot

Source-grounded healthcare information and patient-education Retrieval-Augmented Generation (RAG) web application for **Assumption Medical Diagnostic Center Inc. (AMDC)**, built according to [AMDC_Website_RAG_Chatbot_Project_Manual.pdf](AMDC_Website_RAG_Chatbot_Project_Manual.pdf).

> **Safety boundary:** This assistant provides general health education strictly from approved PDF documents. It is **not** a diagnostic tool, prescription service, laboratory-result interpreter, appointment-booking system, or emergency-response service.

---

## Key Features

- **Strict PDF-Grounded RAG:** Retrieves passages only from `approval_status=approved` PDFs in ChromaDB (`vector_db/`), combining dense semantic search (`sentence-transformers/all-MiniLM-L6-v2`) with BM25 lexical and exact-phrase reranking, and abstains when cosine distance exceeds `AMDC_RELEVANCE_THRESHOLD`.
- **Zero-Hallucination Generation (`auto` mode):** Uses a local Ollama LLM (`llama3.2:3b`) when running, and automatically falls back to `ExtractiveGroundedGenerator`—which strips PDF header/superscript artifacts and selects complete, query-focused sentences directly from retrieved passages with `[S#]` page citations.
- **Deterministic Safety & Conduct Routing:** Evaluates emergencies and self-harm triage first, blocks prompt injection, responds calmly to profanity/threats/inappropriate input, enforces clinical boundaries (no diagnosis, prescriptions, lab interpretation, appointments, or patient records), and handles standalone greetings/thanks cleanly.
- **Hospital-Friendly Web Interface:**
  - Collapsible **Recent Chats** sidebar stored locally in the browser (`localStorage`).
  - Custom AMDC chatbot avatar, calm greeting, short quick-prompt pills, and smooth shimmer-to-answer reveal.
  - Compact clickable citation pills (`[S1] Title · Page X`) that expand inline with excerpts and official source links, plus a searchable **Approved Sources** drawer and **Safety & Privacy** modal.
  - Unified **Settings & Accessibility** menu with **Language** (`English`, `Filipino`, `Ilocano`), **Appearance** (`Light`, `Dark`, `System`), **Text Size** (`Default`, `Large`, `Extra Large`), **High Contrast**, **Reduce Motion**, and a **Read Aloud** speech-synthesis toggle.

---

## Project Contents

```text
AMDC-Chatbot/
├── AMDC_Website_RAG_Chatbot_Project_Manual.pdf   # Project implementation manual (v2.0)
├── README.md                                     # Project documentation & setup guide
├── requirements.txt                              # Pinned Python dependencies
├── .env.example                                  # Environment variable template (copy to .env)
├── backend/
│   ├── api/
│   │   └── app.py                                # FastAPI app, /chat, /api/status, /api/sources, /health, UI hosting
│   ├── config/
│   │   └── settings.py                           # Environment-driven configuration loader (.env)
│   ├── generation/
│   │   ├── extractive.py                         # ExtractiveGroundedGenerator & HybridGenerator
│   │   ├── ollama_client.py                      # Ollama adapter & SourceCitation builder
│   │   ├── prompt.py                             # Manual Appendix B grounded prompt builder
│   │   ├── safety.py                             # Deterministic safety, conduct & courtesy router (EN/FIL/ILO)
│   │   └── text_cleanup.py                       # PDF header, superscript & boundary fragment sanitizer
│   ├── ingestion/
│   │   ├── chunking.py                           # Paragraph-aware chunking with page metadata
│   │   ├── extractor.py                          # Page-level PDF text extraction via pypdf
│   │   ├── metadata.py                           # Provenance & approval-status schema
│   │   └── pipeline.py                           # Manifest-driven ingestion pipeline
│   └── retrieval/
│       ├── embeddings.py                         # SentenceTransformer embedding adapter
│       ├── indexing.py                           # Batch & incremental ChromaDB index builders
│       └── vector_store.py                       # ChromaVectorStore with hybrid BM25 + dense reranking
├── frontend/
│   ├── index.html                                # Accessible chat workspace, drawers & settings modal
│   ├── styles.css                                # Clinical light/dark themes, accessibility & shimmer styles
│   └── app.js                                    # Chat state, local history, progressive reveal & Read Aloud
├── amdc-website-pdfs/                            # 8 approved topic-specific AMDC website PDFs + manifest.json
├── data/
│   ├── amdc/
│   │   └── pdfs/                                 # Consolidated AMDC official website PDF + manifest.json
│   └── who/
│       ├── pdfs/                                 # 119 approved WHO PDFs + manifest.json
│       └── topics/                               # WHO health-topics inventory (who-health-topics.txt)
├── docs/
│   ├── knowledge-base-governance.md              # Document approval & provenance rules
│   └── decisions/0001-phase-0-foundation.md      # Phase 0 architecture decision record
├── scripts/
│   ├── build_who_index.py                        # One-shot WHO index builder
│   ├── build_who_index_incremental.py            # Memory-bounded per-PDF index builder (recommended)
│   ├── discover_who_pdfs.py                      # WHO PDF discovery utility
│   └── discover_more_who_pdfs.py                 # Extended WHO PDF discovery utility
├── tests/
│   ├── api/test_app.py                           # FastAPI endpoint, abstention & conduct tests
│   ├── fixtures/synthetic_who_fact.txt           # Synthetic test fixture
│   ├── retrieval/test_vector_store.py            # Approval filter & hybrid rerank tests
│   ├── safety/test_safety.py                     # Safety, profanity, threat, courtesy & multilingual tests
│   └── unit/                                     # Extractive, prompt, ingestion, metadata & pipeline tests
└── vector_db/                                    # Local generated ChromaDB index (gitignored, created at setup)
```

---

## Setup Guide (By Device)

### Prerequisites

- **Python 3.11 or 3.12** *(recommended: Python 3.12 has prebuilt wheels for all pinned dependencies such as `chromadb==1.1.1` and `sentence-transformers==4.1.0`; avoid Python 3.13+ for this dependency set).*
- **Git** (to clone the repository).
- **Internet access during initial setup** (to download Python packages and the `sentence-transformers/all-MiniLM-L6-v2` embedding model on first index build).
- **Optional:** [Ollama](https://ollama.com/) if you want local LLM phrasing (`llama3.2:3b`) instead of deterministic extractive answers.

---

### Option A: Windows (PowerShell)

1. **Clone the repository and enter the folder:**
   ```powershell
   git clone <repository-url>
   cd AMDC-Chatbot
   ```

2. **Create a Python 3.12 virtual environment:**
   ```powershell
   py -3.12 -m venv .venv
   ```
   *(If `py` is not available, pass the full path to Python 3.12, e.g. `python -m venv .venv` after verifying `python --version` is 3.11 or 3.12.)*

3. **Install dependencies:**
   ```powershell
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

4. **Create your `.env` file:**
   ```powershell
   Copy-Item .env.example .env
   ```

5. **Build the local RAG vector index (`vector_db/`):**
   ```powershell
   .venv\Scripts\python.exe scripts\build_who_index_incremental.py
   ```
   This extracts all 128 approved PDFs (`data/who/pdfs/`, `data/amdc/pdfs/`, and `amdc-website-pdfs/`) and persists embeddings into `vector_db/`. On a CPU-only laptop this typically takes a few minutes on the first run.

6. **Run the automated test suite:**
   ```powershell
   .venv\Scripts\python.exe -m pytest -v
   ```

7. **Start the website locally:**
   ```powershell
   .venv\Scripts\python.exe -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
   ```
   Open **http://127.0.0.1:8000** in your browser.

---

### Option B: macOS & Linux (`bash` / `zsh`)

1. **Clone the repository and enter the folder:**
   ```bash
   git clone <repository-url>
   cd AMDC-Chatbot
   ```

2. **Create a Python 3.11 or 3.12 virtual environment:**
   ```bash
   python3.12 -m venv .venv
   ```
   *(If your default `python3` is 3.11 or 3.12, `python3 -m venv .venv` also works.)*

3. **Install dependencies:**
   ```bash
   .venv/bin/python -m pip install -r requirements.txt
   ```

4. **Create your `.env` file:**
   ```bash
   cp .env.example .env
   ```

5. **Build the local RAG vector index (`vector_db/`):**
   ```bash
   .venv/bin/python scripts/build_who_index_incremental.py
   ```

6. **Run the automated test suite:**
   ```bash
   .venv/bin/python -m pytest -v
   ```

7. **Start the website locally:**
   ```bash
   .venv/bin/python -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
   ```
   Open **http://127.0.0.1:8000** in your browser.

---

## Optional: Using Local Ollama for Generation

By default, `.env.example` sets `AMDC_GENERATION_MODE=auto`.

- **Without Ollama installed/running:** `HybridGenerator` automatically falls back to `ExtractiveGroundedGenerator`, returning strictly verbatim sentences from the retrieved PDFs with `[S#]` citations.
- **With Ollama:**
  1. Install Ollama from https://ollama.com/ and start the Ollama service.
  2. Pull the configured model:
     ```bash
     ollama pull llama3.2:3b
     ```
  3. Restart `uvicorn`. You can also force `"extractive"` or `"ollama"` via `AMDC_GENERATION_MODE` in `.env`.

---

## Environment Variables (`.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `AMDC_APP_ENV` | `development` | Application environment label |
| `AMDC_LOG_LEVEL` | `INFO` | Logging level |
| `AMDC_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model used consistently for indexing & search |
| `AMDC_LLM_MODEL` | `llama3.2:3b` | Local Ollama model name (when `ollama` or `auto` is active) |
| `AMDC_OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama server URL |
| `AMDC_VECTOR_DB_PATH` | `./vector_db` | Path to local ChromaDB persistence directory |
| `AMDC_TOP_K` | `4` | Base number of retrieved passages |
| `AMDC_RELEVANCE_THRESHOLD` | `0.45` | Maximum cosine distance allowed before abstaining |
| `AMDC_GENERATION_MODE` | `auto` | `auto` (Ollama with extractive fallback), `ollama`, or `extractive` |

---

## API Endpoints

- `GET /` — Serves the AMDC Healthcare Chatbot web application.
- `GET /health` — Health check (`{"status": "ok"}`).
- `GET /api/status` — Returns indexed chunk count, approved PDF count, active generation mode, and supported languages (`["en", "fil", "ilo"]`).
- `GET /api/sources` — Returns the approved PDF register loaded from `data/amdc/pdfs/manifest.json`, `amdc-website-pdfs/manifest.json`, and `data/who/pdfs/manifest.json`.
- `GET /api/pdfs/{filename}` — Serves any approved PDF inline so citations open directly to the source page.
- `POST /chat` — Accepts `{"question": "...", "language": "en" | "fil" | "ilo"}` and returns the grounded answer, citations, safety category, abstention flag, and escalation guidance.

---

## Troubleshooting

- **Offline / restricted network after initial setup:** Once `sentence-transformers/all-MiniLM-L6-v2` is cached in your Hugging Face cache during Step 5, you can start the server offline by setting `HF_HUB_OFFLINE=1` before running `uvicorn`.
- **Port `8000` already in use:** Start Uvicorn on another port (e.g., `--port 8001`) and open `http://127.0.0.1:8001`.
- **Chat history & settings:** Recent chats (`amdc_chat_sessions_v1`) and display/accessibility preferences (`amdc_settings_v1`) are stored locally in the user's browser `localStorage` and are not sent to any external server.
