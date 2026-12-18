# RAG System Integration Guide

![Cloud-First Free-Tier Enterprise Agentic Architecture](assets/image.png)

## 1. Overview

This platform provides a containerized FastAPI backend, a Semantic Kernel CLI gateway, and a React + TypeScript SSE frontend backed by free-tier-friendly cloud services (**Groq**, **NVIDIA NIM**, **Google AI Studio**, **LlamaCloud / LlamaParse**, and **Pinecone Serverless**).

### Free-Tier Quota & Resilience Features
- **LlamaCloud Deduplication (`CONFIG_A`):** Queries `list_pipeline_documents` before batch-upserting so existing documents are not re-indexed.
- **Local Markdown Caching (`CONFIG_B` / `CONFIG_C`):** `LlamaParseDocumentLoader` caches parsed output in `<dir>/.llamaparse_cache/<filename>.md` (and supports manual `<stem>.md` overrides) to avoid re-spending LlamaParse credits.
- **Batched Embeddings & Key Rotation:** `GoogleAIEmbedModel` batches texts (`EMBEDDING_BATCH_SIZE=5`), throttles requests (`EMBEDDING_RPM_LIMIT=14`), applies exponential backoff on 429s, and rotates through `GOOGLE_GENAI_API_KEYS` automatically when a key hits quota.

---

## 2. Environment Variables Reference

Copy `.env.example` to `.env` in the repository root.

| Variable | Default | Description |
| :--- | :--- | :--- |
| `LAYER3_CONFIG` | `A` | `A` (LlamaCloud Managed), `B` (LlamaParse + Google Embeddings + Pinecone), or `C` (LlamaParse + Ollama + Pinecone) |
| `CLIENT_CONFIG_PATH` | `configs/conversational_rag.yaml` | Default YAML scenario path when no `scenario` parameter is passed |
| `RAG_DATA_DIR` | `./data` | Local directory for uploaded/staged documents |
| `RAG_API_KEY` | *(unset → dev mode)* | Expected `X-API-Key` header value. Note: React UI currently sends `myAPI` |
| `DATABASE_URL` | `sqlite:///./data/rag_sessions.db` | SQLAlchemy database URL for conversation sessions |
| `LLM_PROVIDER` | `GROQ` | `GROQ`, `NVIDIA`, or `GOOGLE_AI` |
| `LLM_MODEL` | Provider-dependent | Overrides default model (`llama-3.3-70b-versatile`, `nvidia/nemotron-3-ultra-550b-a55b`, `models/gemma-4-31b-it`) |
| `GROQ_API_KEY` | — | Required when `LLM_PROVIDER=GROQ` (or as L1/L2 fallback when `LLM_PROVIDER=GOOGLE_AI`) |
| `NVIDIA_API_KEY` | — | Required when `LLM_PROVIDER=NVIDIA` |
| `LLAMAINDEX_API_KEY` | — | Required for LlamaCloud (`CONFIG_A`), LlamaParse (`CONFIG_B`/`C`), and `/api/parse_document` |
| `LLAMACLOUD_PIPELINE_NAME` | `enterprise-pipeline` | Target LlamaCloud pipeline/index name |
| `LLAMACLOUD_PROJECT_NAME` | `Default` | Target LlamaCloud project name (`from_env()` defaults to `Test` if unset) |
| `LLAMACLOUD_PROJECT_ID` | *(optional)* | Optional LlamaCloud project UUID |
| `GOOGLE_GENAI_API_KEY` | — | Google AI Studio key (supports single key or comma-separated list) |
| `GOOGLE_GENAI_API_KEYS` | *(optional)* | Comma-separated pool of Google AI keys for automatic rotation |
| `PINECONE_API_KEY` | — | Required when `LAYER3_CONFIG=B` or `C` |
| `PINECONE_INDEX_NAME` | `enterprise-index` | Pinecone Serverless index name |
| `OLLAMA_MODEL` | `nomic-embed-text` | Ollama embedding model (`LAYER3_CONFIG=C`) |
| `RAG_FREE_TIER_MODE` | `true` | Enables conservative RPM throttling (`false` disables embedding throttling and increases LlamaParse workers) |
| `LLAMAPARSE_TIER` | `cost_effective` | `cost_effective`, `agentic`, or `agentic_plus` |
| `LLAMAPARSE_LANGUAGE` | `es` | Document OCR/parsing language hint |
| `LLAMAPARSE_FILE_DELAY` | `2.0` | Delay (seconds) between LlamaParse file uploads |
| `LLAMAPARSE_NUM_WORKERS` | `2` | Concurrent LlamaParse workers (capped at 5 in loader) |
| `EMBEDDING_BATCH_SIZE` | `5` | Texts per Google `embed_content` API call |
| `EMBEDDING_RPM_LIMIT` | `14` | Max embedding requests/minute (`0` = unlimited) |
| `EMBEDDING_MAX_RETRIES` | `3` | Retry attempts on quota/429 errors |

---

## 3. REST & SSE API Reference (`src/api/main.py`)

Authentication uses header `X-API-Key` (`src/api/auth.py`). When `RAG_API_KEY` is unset, authentication enters development bypass mode (`"development_key"`).

### `GET /health`
Returns `{"status": "ok"}`. No auth required.

### `POST /chat`
Synchronous execution of the full multi-agent pipeline.
- **Request Body (`ChatRequest`):**
  ```json
  {
    "message": "What is the employee offboarding procedure?",
    "scenario": "conversational_rag",
    "session_id": "optional-uuid",
    "history": [{"role": "user", "content": "..."}],
    "language": "en"
  }
  ```
- **Response (`ChatResponse`):**
  ```json
  {
    "session_id": "generated-or-provided-uuid",
    "response": "# FINAL HR RESPONSE\n..."
  }
  ```

### `POST /chat/stream`
Streams real-time pipeline progress using Server-Sent Events (`EventSourceResponse`).
- **Request Body:** Same `ChatRequest` schema as `/chat`.
- **SSE Events:** Each event has `event: message` and `data: <JSON string>`:
  - `{"event": "status", "data": "..."}` — Router, CrewAI step callbacks, and AutoGen debate turn previews.
  - `{"event": "draft", "data": "..."}` — Full Markdown draft produced by CrewAI before AutoGen critique.
  - `{"event": "final", "data": "..."}` — Final grounded Markdown report after AutoGen debate & editor rewrite.
  - `{"event": "error", "data": "..."}` — Returned if Layer 2 guardrails block the query or an exception occurs.

### `POST /api/parse_document`
Multipart file upload (`file`) parsed ephemerally via LlamaParse (`result_type="markdown"`) without indexing into vector storage. Used by the frontend in `compliance_auditor` mode.
- **Response:** `{"filename": "contract.pdf", "text": "<parsed markdown>"}`

### `GET /api/documents`
Lists `.pdf`, `.txt`, `.md`, `.csv`, `.docx` files in `RAG_DATA_DIR` alongside their ingestion status (`SUCCESS`, `PROCESSING`, `ERROR`, `PENDING`, or `PENDING_UPLOAD`) from LlamaCloud (`CONFIG_A`) or Pinecone (`CONFIG_B`/`C`).

### `POST /api/documents/upload`
Uploads a multipart `file` into `RAG_DATA_DIR`.

### `POST /api/documents/ingest`
Triggers `build_ingestion_pipeline()` synchronously to parse and index pending documents in `RAG_DATA_DIR`.

### `DELETE /api/documents/{filename}`
Deletes the local file in `RAG_DATA_DIR` and, when `LAYER3_CONFIG=A`, deletes the matching document from the active LlamaCloud pipeline.

---

## 4. Setup & Running Locally

### Backend Setup
```bash
python -m venv .rag_env
# Windows: .rag_env\Scripts\activate
# macOS/Linux: source .rag_env/bin/activate

pip install -r requirements.txt
pip install fastapi uvicorn sqlalchemy sse-starlette nest_asyncio python-multipart pinecone-client llama-parse llama-cloud-services "autogen-agentchat~=0.4" "autogen-ext[openai]~=0.4" "crewai[tools]" langgraph pyyaml

uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir src
```

### Frontend Setup (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```
Vite proxies `/api` and `/chat` requests to `http://127.0.0.1:8000` (configured in `frontend/vite.config.ts`).

### Programmatic Ingestion Example
```python
from src.ingestion import build_ingestion_pipeline

index = build_ingestion_pipeline(data_dir="./data")
```

---

## 5. Verification & Testing

Run the integration test script (requires valid API keys in `.env`):
```bash
python -m tests.test_integration
```
Tests executed: `Imports`, `Configuration`, `Google Embeddings`, `LlamaParse Loader`, `Full Pipeline`, and `Upload and Processing`.

---

## 6. Obtaining Provider API Keys

- **Groq:** [https://console.groq.com/](https://console.groq.com/) → `GROQ_API_KEY`
- **NVIDIA NIM:** [https://build.nvidia.com/](https://build.nvidia.com/) → `NVIDIA_API_KEY`
- **LlamaCloud / LlamaParse:** [https://cloud.llamaindex.ai/](https://cloud.llamaindex.ai/) → `LLAMAINDEX_API_KEY`
- **Google AI Studio:** [https://aistudio.google.com/](https://aistudio.google.com/) → `GOOGLE_GENAI_API_KEY`
- **Pinecone:** [https://app.pinecone.io/](https://app.pinecone.io/) → `PINECONE_API_KEY`

---

## 7. Troubleshooting

- **`ModuleNotFoundError: No module named 'src'`:** Run commands from the repository root using module notation (`python -m src.gateway`, `python -m tests.test_integration`, `uvicorn src.api.main:app`).
- **`401 Unauthorized` from React UI:** Ensure `RAG_API_KEY` in `.env` is either unset (dev bypass) or set to `myAPI` to match the current header in `frontend/src/components/Chat.tsx` and `Sidebar.tsx`.
- **`FileNotFoundError: Configuration file not found`:** Ensure the `scenario` parameter matches a `<scenario>.yaml` file inside `configs/`. Note that scenarios created in the UI `NewScenarioModal` are currently in-memory only unless saved into `configs/`.
- **Rate Limit (`429`) Errors:** Groq free tier allows ~30 RPM per model, and Google AI Studio enforces per-project RPM/TPM limits. Add multiple Google keys to `GOOGLE_GENAI_API_KEYS` or set `RAG_FREE_TIER_MODE=true`.
