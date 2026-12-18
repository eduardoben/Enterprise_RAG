# Enterprise Multi-Agent RAG Pipeline

A **domain-agnostic, 5-layer Multi-Agent Retrieval-Augmented Generation (RAG) platform** that combines **FastAPI**, **Microsoft Semantic Kernel**, **LangGraph**, **LlamaIndex / LlamaCloud**, **CrewAI**, and **Microsoft AutoGen v0.4** behind a **YAML-driven scenario engine** and a **React + TypeScript SSE streaming interface**.

Designed to run reliably on **free-tier cloud APIs** (Groq, Google AI Studio, LlamaCloud / LlamaParse, Pinecone Serverless) with built-in rate-limit resilience, deduplication, and adversarial quality control.

> **For AI Agents & Coding Assistants:** See [AGENTS.md](AGENTS.md) for the machine-oriented repository map, runtime invariants, API/SSE contracts, and known gotchas.

---

## Why This Architecture?

Most RAG applications rely on a single prompt or a single agent framework, which leads to brittle retrieval, unverified claims, and domain logic hardcoded in Python. **Enterprise_RAG** solves this through three core engineering principles:

1. **Multi-Orchestrator Specialization:** Instead of forcing one framework to do everything, each layer uses the tool best suited for its job—Semantic Kernel for enterprise plugin wrapping, LangGraph for deterministic routing & PII guardrails, LlamaIndex/LlamaCloud for layout-aware hybrid retrieval, CrewAI for role-based multi-step research, and AutoGen v0.4 for adversarial critique & anti-hallucination rewriting.
2. **Domain-Agnostic YAML Engine:** The FastAPI/Python orchestration core (`src/`) is completely decoupled from business personas, tasks, and prompts (`configs/*.yaml`). Switching from **HR Policy Q&A** to **Compliance Auditing**, **Contract Negotiation**, or **Incident Investigation** takes a single YAML switch.
3. **Free-Tier Cloud Resilience:** Built-in SHA-256/pipeline deduplication, local `.llamaparse_cache` markdown caching, configurable RPM throttling, exponential backoff, and automatic multi-key rotation for Google AI embeddings (`GOOGLE_GENAI_API_KEYS`).

---

## System Architecture (5 Layers)

![Cloud-First Free-Tier Enterprise Agentic Architecture](docs/assets/image.png)

### Layer Breakdown

| Layer | Component | Framework / Tech | Responsibility | Source |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **API & Enterprise Gateway** | `FastAPI` + `Semantic Kernel` + `SQLite` | Exposes REST & SSE streaming endpoints (`/chat`, `/chat/stream`), manages SQLite session history, and wraps the full pipeline as a Semantic Kernel `CompliancePlugin` for CLI/enterprise execution. | [`src/api/main.py`](src/api/main.py), [`src/gateway.py`](src/gateway.py) |
| **2** | **State Machine & Guardrails** | `LangGraph` + `LangChain` | Deterministic `START → evaluate → guardrails → END` graph that classifies user intent and blocks PII (names, CURP, RFC, addresses), credentials, or disallowed content before downstream agents run. | [`src/routing.py`](src/routing.py) |
| **3** | **Data Engine & Ingestion** | `LlamaIndex` + `LlamaCloud` / `LlamaParse` + `Pinecone` | Layout-aware parsing (PDF, DOCX, CSV, MD, TXT) and hybrid dense/sparse vector retrieval + reranking (`CONFIG_A`), or local LlamaParse + Google `gemini-embedding-001` / Ollama + Pinecone (`CONFIG_B` / `CONFIG_C`). | [`src/ingestion.py`](src/ingestion.py), [`src/parsers/llamaparse_loader.py`](src/parsers/llamaparse_loader.py) |
| **4** | **Analysis Workforce** | `CrewAI` | Dynamically compiles `Agent` and sequential `Task` graphs from the active YAML scenario, injects `{user_query}`, and queries Layer 3 directly via the `Query Enterprise Knowledge Base` retriever tool. | [`src/crew_analysis.py`](src/crew_analysis.py) |
| **5** | **Adversarial Validation Sandbox** | `AutoGen v0.4` | Runs a `RoundRobinGroupChat` between an Evaluator and a Defender to stress-test the CrewAI draft, followed by a grounded Final Editor rewrite that preserves factual bounds and matches the user query's language. | [`src/debate.py`](src/debate.py) |

### Execution Flow

```mermaid
graph TD
    classDef api fill:#0f172a,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;
    classDef core fill:#1e3a5f,stroke:#fbbf24,stroke-width:2px,color:#f8fafc;
    classDef cloud fill:#e0f2fe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e;
    classDef db fill:#ecfdf5,stroke:#059669,stroke-width:2px,color:#064e3b;

    User([React UI / REST Client]) -->|POST /chat or /chat/stream| FastAPI[1. FastAPI + SQLite Sessions]:::api
    CLI([Enterprise CLI]) -->|python -m src.gateway| SK[1. Semantic Kernel CompliancePlugin]:::api

    FastAPI --> Router
    SK --> Router

    subgraph "Orchestration Core (src/)"
        Router{2. LangGraph Router\nIntent + PII Guardrails}:::core
        Router -->|UNSAFE| Blocked([⛔ Blocked Response])
        Router -->|SAFE| Crew[4. CrewAI Workforce\nDynamic YAML Agents & Tasks]:::core
        LlamaIndex[3. LlamaIndex Query Engine\nHybrid / Vector Retrieval]:::core -.->|query_enterprise_knowledge| Crew
        Crew -->|Draft Report| AutoGen[5. AutoGen v0.4 Sandbox\nAdversarial Debate + Editor Rewrite]:::core
    end

    subgraph "Configurable Providers (.env)"
        Router -.->|GROQ / NVIDIA| LLM1[LLM Inference]:::cloud
        Crew -.->|GROQ / NVIDIA / GOOGLE_AI| LLM2[Deep Reasoning LLM]:::cloud
        AutoGen -.->|GROQ / NVIDIA / GOOGLE_AI| LLM3[Debate & Rewrite LLM]:::cloud

        LlamaIndex -->|CONFIG_A| LCloud[(LlamaCloud Managed\nParse + Hybrid Index + Rerank)]:::db
        LlamaIndex -->|CONFIG_B / C| LParse[LlamaParse API + Cache]:::cloud
        LParse -->|CONFIG_B| Gemini[Google gemini-embedding-001\n3072-dim + Key Rotation]:::cloud
        LParse -->|CONFIG_C| Ollama[Ollama nomic-embed-text]:::cloud
        Gemini --> Pinecone[(Pinecone Serverless)]:::db
        Ollama --> Pinecone
    end

    AutoGen --> Final([Validated Enterprise Report])
```

---

## Key Features

- **Real-Time SSE Streaming UI (`frontend/`):** React 19, TypeScript, Vite, Tailwind CSS, dark/light theme, bilingual (`EN` / `ES` via `i18next`), XSS-safe `StreamingMarkdownRenderer` (`DOMPurify` + `react-markdown`), document upload/ingestion status sidebar, and an interactive YAML **New Scenario Modal**.
- **9 Ready-to-Use Domain Scenarios (`configs/`):** Switch personas at runtime via the UI selector, API `scenario` field, or `CLIENT_CONFIG_PATH`.
- **Dynamic Multi-Provider LLM Support:** Switch seamlessly across `GROQ`, `NVIDIA`, and `GOOGLE_AI` via `LLM_PROVIDER` and `LLM_MODEL` in `.env`.
- **3 Layer-3 Storage & Embedding Modes (`LAYER3_CONFIG`):**
  - `A` — **LlamaCloud Managed Pipeline** (zero-config parsing, chunking, hybrid dense+sparse search with `alpha=0.7`, and reranking).
  - `B` — **LlamaParse + Google AI Embeddings + Pinecone** (3072-dim `gemini-embedding-001` with RPM throttling, exponential backoff, and multi-key rotation).
  - `C` — **LlamaParse + Ollama + Pinecone** (local `nomic-embed-text` embeddings).
- **Ephemeral Document Auditing (`/api/parse_document`):** In `compliance_auditor` mode, upload a file directly into the chat input to parse and audit it against the corporate knowledge base without indexing it into permanent vector storage.
- **Stateful Conversation Persistence:** SQLite via SQLAlchemy (`DATABASE_URL`, default `sqlite:///./data/rag_sessions.db`) preserves multi-turn context per `session_id`.

---

## Tech Stack

| Category | Technologies |
| :--- | :--- |
| **Backend & API** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, SSE-Starlette, SQLAlchemy, SQLite |
| **Agent Orchestrators** | Microsoft Semantic Kernel, LangGraph, LangChain, CrewAI, Microsoft AutoGen v0.4 (`autogen-agentchat`) |
| **RAG & Parsing** | LlamaIndex, LlamaCloud Services, LlamaParse, Pinecone Serverless, Google GenAI (`google-genai`), Ollama |
| **LLM Inference** | Groq Cloud (`llama-3.3-70b-versatile`), NVIDIA NIM (`nvidia/nemotron-3-ultra-550b-a55b`), Google AI (`gemma-4-31b-it`) |
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS 4, `i18next`, `react-markdown`, `remark-gfm`, `DOMPurify`, `js-yaml` |
| **Containerization** | Docker (`python:3.12-slim`), Docker Compose |

---

## Available Domain Scenarios (`configs/`)

| Scenario Key | Display / Purpose | CrewAI Workforce | AutoGen Debate Pair |
| :--- | :--- | :--- | :--- |
| `default_client` | Domain-Agnostic Corporate Audit | Primary Policy Auditor + Technical Systems Specialist | `Strict_Evaluator` vs `Policy_Defender` |
| `conversational_rag` | Conversational HR Q&A Platform | Senior HR Auditor + Employee Relations Manager | `Labor_Lawyer` vs `HR_Specialist` |
| `compliance_auditor` | Automated Compliance Auditor | Senior Policy Auditor + Corporate Risk Assessor | `Legal_Counsel` vs `Ethics_Officer` |
| `contract_negotiator` | Contract & Policy Negotiator | Labor Policy Analyst | `Union_Representative` vs `Corporate_Executive` |
| `cross_border_resolver` | Cross-Border Legal & Tax Resolver | International Tax Specialist + Global Legal Expert | `International_Compliance_Officer` vs `Global_Strategy_Lead` |
| `document_robustness_checker` | Document Robustness & Quality Checker | Senior Structural Analyst + Factual Content Verifier | `Senior_Quality_Assurance` vs `Lead_Author` |
| `hr_domain_config` | HR Policy & Talent Management | Senior HR Administrator + Talent & Culture Specialist | `HR_Director` vs `HR_Specialist` |
| `incident_investigator` | Corporate Incident Investigator | Lead Security Investigator + HR & Compliance Enforcer | `Chief_Risk_Officer` vs `Lead_Investigator` |
| `domain_template_v1` | Generic Domain Template | Primary Domain Analyst + Secondary Reviewer | `Domain_Evaluator` vs `Domain_Defender` |

---

## Repository Structure

```text
Enterprise_RAG/
├── AGENTS.md                        # Structured technical guide for AI coding agents
├── README.md                        # Portfolio overview & setup guide
├── .env.example                     # Environment variable template (copy to .env)
├── Dockerfile                       # Non-root Python 3.12 production container
├── docker-compose.yml               # Local containerized service definition
├── requirements.txt                 # Core Python dependencies
├── configs/                         # 9 YAML domain scenario definitions
├── docs/
│   ├── ARCHITECTURE.md              # Deep dive into the 5-layer architecture & flows
│   ├── INTEGRATION_GUIDE.md         # API reference, SSE events & provider setup
│   ├── CLIENT_ONBOARDING.md         # Guide to creating & deploying new YAML scenarios
│   ├── QUICK_REFERENCE.md           # Developer cheat sheet
│   ├── DESIGN.md                    # Frontend UI/UX design system specification
│   └── assets/image.png             # High-level architecture diagram
├── examples/
│   ├── examples.py                  # Standalone usage demos (ingestion, query, router)
│   └── check_models.py              # Utility to list available Google AI embedding models
├── frontend/                        # React 19 + TypeScript + Vite web application
│   ├── src/components/
│   │   ├── Sidebar.tsx              # Scenario selector, KB upload/ingest/delete, theme & i18n
│   │   ├── Chat.tsx                 # SSE streaming chat & ephemeral document auditor
│   │   ├── NewScenarioModal.tsx     # Live YAML editor & validator modal
│   │   └── chat/StreamingMarkdownRenderer.tsx
│   └── vite.config.ts               # Proxies /api and /chat to FastAPI (:8000)
├── src/
│   ├── config.py                    # RAGConfig, env loader, YAML scenario loader
│   ├── gateway.py                   # Layer 1: Semantic Kernel plugin & SSE pipeline runner
│   ├── routing.py                   # Layer 2: LangGraph intent classifier & PII guardrails
│   ├── ingestion.py                 # Layer 3: LlamaCloud / LlamaParse + Pinecone pipelines
│   ├── crew_analysis.py             # Layer 4: Dynamic CrewAI agents, tasks & retriever tool
│   ├── debate.py                    # Layer 5: AutoGen v0.4 debate + grounded final rewrite
│   ├── api/
│   │   ├── main.py                  # FastAPI routes (/health, /chat, /chat/stream, /api/documents/*)
│   │   ├── auth.py                  # X-API-Key dependency
│   │   ├── models.py                # Pydantic request/response schemas
│   │   ├── state.py                 # SQLAlchemy SQLite session persistence
│   │   └── static/index.html        # Lightweight fallback HTML UI (/ui)
│   ├── embeddings/google_embeddings.py
│   ├── parsers/llamaparse_loader.py
│   └── providers/groq_llm.py
└── tests/
    └── test_integration.py          # Integration verification suite
```

---

## Quick Start

### 1. Configure Environment Variables

Copy `.env.example` to `.env` and add your API keys:

```bash
cp .env.example .env
```

Minimum required keys for the default setup (`LAYER3_CONFIG=A`, `LLM_PROVIDER=GROQ`):
- `GROQ_API_KEY` — from [Groq Console](https://console.groq.com/)
- `LLAMAINDEX_API_KEY` — from [LlamaCloud](https://cloud.llamaindex.ai/)
- *(Optional for `CONFIG_B`)* `GOOGLE_GENAI_API_KEY` and `PINECONE_API_KEY`

### 2. Local Development (Backend + Frontend)

> **Note on dependencies:** `requirements.txt` contains the core AI libraries; if deploying outside Docker, ensure API and orchestrator extras (`fastapi`, `uvicorn`, `sqlalchemy`, `sse-starlette`, `nest-asyncio`, `python-multipart`, `pinecone-client`, `autogen-ext[openai]~=0.4`, `crewai[tools]`, `langgraph`, `pyyaml`, `llama-cloud-services`) are installed in your virtual environment.

```bash
# 1. Create and activate virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

# 2. Install Python dependencies
pip install -r requirements.txt
pip install fastapi uvicorn sqlalchemy sse-starlette nest_asyncio python-multipart pinecone-client llama-parse llama-cloud-services "autogen-agentchat~=0.4" "autogen-ext[openai]~=0.4" "crewai[tools]" langgraph pyyaml

# 3. Start the FastAPI backend (port 8000)
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir src

# 4. In a second terminal, start the React frontend (port 5173)
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (React UI), `http://localhost:8000/docs` (Swagger API docs), or `http://localhost:8000/ui/index.html` (lightweight HTML client).

### 3. Docker Compose Deployment

```bash
docker-compose up --build client_default
```

### 4. CLI Gateway & Integration Tests

```bash
# Run the Semantic Kernel CLI pipeline using CLIENT_CONFIG_PATH
python -m src.gateway

# Run integration tests (requires valid API keys in .env)
python -m tests.test_integration
```

---

## API Endpoints Overview

All protected routes require `X-API-Key` when `RAG_API_KEY` is set (defaults to dev mode if `RAG_API_KEY` is unset).

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check (`{"status": "ok"}`) |
| `POST` | `/chat` | Synchronous pipeline execution returning `ChatResponse` |
| `POST` | `/chat/stream` | SSE stream emitting `status`, `draft`, `final`, and `error` JSON events |
| `POST` | `/api/parse_document` | Ephemeral LlamaParse extraction (returns Markdown without indexing) |
| `GET` | `/api/documents` | Lists local `data/` files and LlamaCloud/Pinecone ingestion status |
| `POST` | `/api/documents/upload` | Uploads a document to `RAG_DATA_DIR` |
| `POST` | `/api/documents/ingest` | Triggers `build_ingestion_pipeline()` |
| `DELETE` | `/api/documents/{filename}` | Deletes a document locally and from LlamaCloud (when `LAYER3_CONFIG=A`) |

---

## Documentation Index

- **[AGENTS.md](AGENTS.md)** — Agent-first system manual, exact symbol map, contracts, and known gotchas.
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** — Detailed 5-layer architecture, sequence diagrams, and design trade-offs.
- **[docs/INTEGRATION_GUIDE.md](docs/INTEGRATION_GUIDE.md)** — Full API & SSE specification, provider configuration, and troubleshooting.
- **[docs/CLIENT_ONBOARDING.md](docs/CLIENT_ONBOARDING.md)** — Creating new YAML domain scenarios and deploying containers.
- **[docs/QUICK_REFERENCE.md](docs/QUICK_REFERENCE.md)** — Commands and configuration cheat sheet.
- **[docs/DESIGN.md](docs/DESIGN.md)** — Frontend visual design system specification.

---

## Security & Portfolio Hygiene Notes

- **Never commit real documents, `.db` session files, or `.env` files.** Keep `data/` excluded from version control and avoid baking private documents into container images.
- **API Key Alignment:** When setting `RAG_API_KEY` in production, update the frontend request header or add a user-supplied key input (note that the React UI currently sends `X-API-Key: myAPI`, whereas `/ui/index.html` provides a password field).
- **CORS:** `src/api/main.py` currently uses `allow_origins=["*"]` for rapid local prototyping; restrict allowed origins to your frontend domain before public production deployment.
