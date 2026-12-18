# AGENTS.md — AI Coding Agent & Automation Guide

> This file provides structured architectural context, file maps, runtime invariants, commands, and safety constraints for AI coding agents working in `Enterprise_RAG`.
> For human-focused overview and portfolio presentation, see [README.md](README.md).

---

## 1. Project Identity & Core Concept

**Enterprise_RAG** is a domain-agnostic, 5-layer Multi-Agent Retrieval-Augmented Generation (RAG) platform.

- **Core design pattern:** Strict separation between the **orchestration engine** (`src/`) and **domain/business logic** (`configs/*.yaml`). Switching the system from HR Q&A to Compliance Auditing or Contract Negotiation requires only changing the active YAML scenario—no Python edits.
- **Dual execution modes:**
  1. **Web API + React UI (Primary):** `FastAPI` (`src/api/main.py`) invokes `run_pipeline_stream()` (`src/gateway.py`) and streams progress/results via Server-Sent Events (SSE) to the React + TypeScript frontend (`frontend/`).
  2. **Enterprise CLI Gateway:** `python -m src.gateway` initializes Microsoft `Semantic Kernel` (`CompliancePlugin.run_full_compliance_pipeline`) and triggers the pipeline from the active YAML `gateway.prompt`.

---

## 2. Repository Map

| Path | Role | Key Symbols / Contents |
| :--- | :--- | :--- |
| `src/config.py` | Central configuration & YAML loader | `RAGConfig`, `RAGConfig.from_env(scenario)`, `Layer3Config`, `LLMProvider`, `LlamaParseTier` |
| `src/gateway.py` | Layer 1 orchestrator & SSE generator | `CompliancePlugin`, `run_pipeline_stream()`, `main()` |
| `src/routing.py` | Layer 2 LangGraph router & PII guardrails | `AgentState`, `evaluate_intent()`, `guardrail_check()`, `build_router()` |
| `src/ingestion.py` | Layer 3 ingestion & retrieval factory | `build_ingestion_pipeline()`, `get_query_engine()`, `_resolve_embed_model()`, `_resolve_llm()` |
| `src/parsers/llamaparse_loader.py` | Layout-aware parser with local `.llamaparse_cache` | `LlamaParseDocumentLoader` |
| `src/embeddings/google_embeddings.py` | Google GenAI batch embedder + key rotation | `GoogleAIEmbeddings`, `GoogleAIEmbedModel` |
| `src/providers/groq_llm.py` | Minimal LangChain LLM wrapper for Groq | `GroqLLM` |
| `src/crew_analysis.py` | Layer 4 dynamic CrewAI workforce | `query_enterprise_knowledge`, `build_compliance_crew()` |
| `src/debate.py` | Layer 5 AutoGen v0.4 adversarial loop + editor | `run_adversarial_sandbox()`, `MAX_DEBATE_TURNS` |
| `src/api/main.py` | FastAPI endpoints & static `/ui` mount | `chat_sync`, `chat_stream`, `parse_document`, `list_documents`, `upload_document`, `ingest_documents`, `delete_document` |
| `src/api/auth.py` | `X-API-Key` FastAPI dependency | `get_api_key()` |
| `src/api/models.py` | Pydantic request/response contracts | `Message`, `ChatRequest`, `ChatResponse` |
| `src/api/state.py` | SQLAlchemy SQLite session store | `SessionHistory`, `get_db()`, `get_session_history()`, `update_session_history()` |
| `src/api/static/index.html` | Legacy minimal HTML/JS SSE test UI | Served at `/ui` |
| `configs/*.yaml` | 9 plug-and-play domain scenarios | `default_client`, `conversational_rag`, `compliance_auditor`, `contract_negotiator`, `cross_border_resolver`, `document_robustness_checker`, `hr_domain_config`, `incident_investigator`, `domain_template_v1` |
| `frontend/` | React 19 + Vite + Tailwind + i18next UI | `App.tsx`, `Sidebar.tsx`, `Chat.tsx`, `NewScenarioModal.tsx`, `StreamingMarkdownRenderer.tsx`, `i18n.ts` |
| `tests/test_integration.py` | End-to-end integration test script | `test_imports`, `test_config`, `test_google_embeddings`, `test_llamaparse_loader`, `test_full_pipeline`, `test_api_upload_and_processing` |
| `examples/` | Usage scripts & Google model lister | `examples.py`, `check_models.py` |
| `docs/` | Detailed technical & onboarding docs | `ARCHITECTURE.md`, `INTEGRATION_GUIDE.md`, `CLIENT_ONBOARDING.md`, `QUICK_REFERENCE.md`, `DESIGN.md`, `assets/image.png` |

---

## 3. Runtime Flow & Data Contracts

### 3.1 Request Lifecycle (`POST /chat/stream`)
1. **API Layer (`src/api/main.py`):** Authenticates `X-API-Key` via `get_api_key()`, loads conversation history from SQLite (`sessions` table in `rag_sessions.db`), prepends history to `full_query`, and opens an `EventSourceResponse`.
2. **Layer 2 — Router (`src/routing.py`):** Compiles LangGraph `START -> evaluate -> guardrails -> END`.
   - `evaluate_intent`: classifies into `compliance_audit | general_query | policy_update | data_request`.
   - `guardrail_check`: returns `SAFE` or `UNSAFE` (rejects PII such as names, CURP, RFC, addresses, credentials, API keys, or disallowed content). If `is_safe == False`, `run_pipeline_stream` emits `{"event": "error", ...}` and aborts.
3. **Layer 4 — CrewAI (`src/crew_analysis.py`):** Dynamically instantiates `Agent` and `Task` objects from `cfg.client_config["crew_agents"]` and `cfg.client_config["crew_tasks"]`, injects `{user_query}`, and executes `Process.sequential`. Agents call `query_enterprise_knowledge` (which calls `get_query_engine(..., similarity_top_k=5)` and uses `query_engine.retriever.retrieve(question)` directly to avoid an extra LlamaIndex synthesis LLM call).
4. **Layer 5 — AutoGen v0.4 (`src/debate.py`):** Runs `RoundRobinGroupChat` between `evaluator_name` and `defender_name` (`MAX_DEBATE_TURNS = 1`, `MaxMessageTermination(2)`), then calls `client.create()` with a final editor rewrite prompt that:
   - Integrates valid critique into the CrewAI draft without inventing new policies/timelines.
   - Translates/aligns the final output to match the language of `query`.
5. **Persistence:** When `"final"` is emitted, `src/api/main.py` saves the user message and final report to SQLite.

### 3.2 SSE Event Contract (`/chat/stream`)
Each SSE `message` carries JSON in `data`:
```json
{"event": "status", "data": "Intent recognized: general_query. Booting up Analysis Workforce..."}
{"event": "draft",  "data": "<markdown string from CrewAI>"}
{"event": "final",  "data": "<markdown string from AutoGen final editor>"}
{"event": "error",  "data": "⛔ Pipeline blocked: ..."}
```

### 3.3 Layer 3 Pipeline Modes (`LAYER3_CONFIG`)
- **`A` (Default):** `LlamaCloudIndex` handles parsing, chunking, embeddings, and hybrid retrieval (`dense_similarity_top_k=2`, `sparse_similarity_top_k=2`, `alpha=0.7`, `enable_reranking=True` in `get_query_engine`; `similarity_top_k=5` when invoked by `query_enterprise_knowledge`). Deduplicates by checking `list_pipeline_documents`.
- **`B`:** `LlamaParseDocumentLoader` (caches parsed `.md` under `<dir>/.llamaparse_cache/<filename>.md` or adjacent `<stem>.md`) + `GoogleAIEmbedModel` (`gemini-embedding-001`, 3072 dims, key rotation on quota errors, RPM throttling) + `PineconeVectorStore`.
- **`C`:** Same `LlamaParseDocumentLoader` + local `OllamaEmbedding` (`nomic-embed-text`) + `PineconeVectorStore`.

### 3.4 YAML Scenario Schema (`configs/*.yaml`)
Every scenario file must define:
- `client_name`: `str`
- `gateway.prompt`: `str`
- `crew_agents`: list of `{id, role, goal, backstory}`
- `crew_tasks`: list of `{id, assigned_agent_id, context_task_ids (optional), description, expected_output}` (supports `{user_query}`)
- `autogen`: `{evaluator_name, evaluator_system, defender_name, defender_system, task_prompt}` (supports `{crewai_draft}` and `{user_query}`)

---

## 4. Development & Verification Commands

### Backend (Python 3.12+)
```bash
# Install dependencies (see note in Section 5 regarding extra runtime packages)
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Run FastAPI backend (development)
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir src

# Run Semantic Kernel CLI gateway
python -m src.gateway

# Run integration test suite (requires configured API keys in .env)
python -m tests.test_integration
```

### Frontend (`frontend/` — Node + Vite + React 19 + TS)
```bash
cd frontend
npm install
npm run dev     # Vite dev server (proxies /api and /chat to http://127.0.0.1:8000)
npm run build   # tsc -b && vite build
npm run lint    # eslint .
```

### Docker
```bash
docker-compose up --build client_default
```

---

## 5. Known Quirks & Constraints for Agents

Read these carefully before modifying code so you do not introduce regressions or false assumptions:

1. **Scenario Resolution Precedence (`src/config.py`):**
   - `RAGConfig.from_env(scenario=None)`: if `scenario` is provided (e.g., from API `ChatRequest.scenario`), it loads `configs/<scenario>.yaml`. Otherwise it loads `CLIENT_CONFIG_PATH` (default `configs/conversational_rag.yaml`).
   - Note: `docker-compose.yml` sets default `CLIENT_CONFIG_PATH` to `configs/domain_template_v1.yaml`, while `frontend/src/App.tsx` initializes state to `'default_client'`.
2. **Frontend Custom Scenarios (`frontend/src/components/NewScenarioModal.tsx`):**
   - Creating a scenario in the UI modal validates YAML client-side via `js-yaml` and appends it to React state (`customScenarios`), **but does not write a `.yaml` file to `configs/` on the backend**. Passing a newly created custom key to `/chat/stream` will raise `FileNotFoundError` in `RAGConfig.from_env(scenario=...)` unless persisted via a backend endpoint or written to `configs/`.
3. **Frontend Hardcoded API Key (`frontend/src/components/Chat.tsx`, `Sidebar.tsx`):**
   - Frontend `fetch()` calls currently send `'X-API-Key': 'myAPI'`. In `src/api/auth.py`, if `RAG_API_KEY` is unset, auth is bypassed (`"development_key"`). If `RAG_API_KEY` is set to anything other than `myAPI`, React UI requests will return `401 Unauthorized`.
4. **LLM Provider Routing (`src/gateway.py`, `src/routing.py`):**
   - `src/crew_analysis.py` and `src/debate.py` support `GROQ`, `NVIDIA`, and `GOOGLE_AI`. However, `src/gateway.py` and `src/routing.py` fall back to Groq (`llama-3.3-70b-versatile`) when `LLM_PROVIDER=GOOGLE_AI`.
   - `src/routing.py` calls `RAGConfig.from_env()` inside `evaluate_intent` and `guardrail_check`, so Layer 2 uses `LLM_MODEL` from `.env` (not hardcoded `llama-3.1-8b-instant` unless configured).
5. **AutoGen Final Rewrite Prompt (`src/debate.py`):**
   - `MAX_DEBATE_TURNS` is set to `1` (2 debate messages) despite the module docstring mentioning 3 turns.
   - The final rewrite prompt at `src/debate.py:175` still contains HR-oriented phrasing (`"You are the final editor for the HR department"`), even when non-HR scenarios run. Preserve or generalize carefully if editing Layer 5.
6. **Dependency Split (`requirements.txt` vs `Dockerfile`):**
   - `Dockerfile` runs a second `pip install` for `pinecone-client`, `llama-parse`, `autogen-agentchat~=0.4`, `autogen-ext[openai]~=0.4`, `crewai[tools]`, `langgraph`, `pyyaml`. Also `src/api/main.py` and `src/api/state.py` import `fastapi`, `uvicorn`, `sqlalchemy`, `sse_starlette`, `nest_asyncio`, and `UploadFile` (`python-multipart`), which are not all pinned in `requirements.txt`.
7. **API Security Caveats:**
   - `src/api/main.py` configures `CORSMiddleware(allow_origins=["*"], allow_credentials=True)` and writes uploaded filenames directly via `os.path.join(..., file.filename)` without path-traversal sanitization (`os.path.basename`).

---

## 6. Privacy & Security Guardrails (Strict)

- **NEVER** commit `.env`, API keys, SQLite databases (`*.db`, `*.sqlite`), real CVs/resumes, real corporate/HR documents, or personal emails/RFCs/CURPs/phones.
- Ensure `data/` remains untracked in Git (`git rm -r --cached data/` if tracked) and never embed real documents inside Docker images (keep `data/` excluded from `Dockerfile`, `.gitignore`, and `.dockerignore`).
- Use only synthetic fixtures for tests and documentation examples.
