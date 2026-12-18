# Architecture Overview

**Enterprise_RAG** implements a multi-orchestrator, 5-layer Retrieval-Augmented Generation (RAG) and Multi-Agent pipeline designed as a domain-agnostic enterprise platform. Rather than forcing a single agent framework to handle routing, ingestion, research, and quality verification, each layer uses a specialized framework stacked behind a unified YAML configuration engine.

> For a concise agent-oriented summary and symbol map, see [`../AGENTS.md`](../AGENTS.md).

---

## 1. Visual Overview

![Cloud-First Free-Tier Enterprise Agentic Architecture](assets/image.png)

---

## 2. End-to-End Request Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as React UI / REST Client
    participant API as FastAPI (src/api/main.py)
    participant DB as SQLite (src/api/state.py)
    participant GW as Gateway (src/gateway.py)
    participant L2 as LangGraph Router (src/routing.py)
    participant L3 as Data Engine (src/ingestion.py)
    participant L4 as CrewAI Workforce (src/crew_analysis.py)
    participant L5 as AutoGen v0.4 (src/debate.py)

    User->>API: POST /chat/stream (message, scenario, session_id, language)
    API->>API: Validate X-API-Key (src/api/auth.py)
    API->>DB: get_session_history(session_id)
    API->>GW: run_pipeline_stream(full_query, scenario, language)
    GW-->>User: SSE {"event": "status", "data": "Pipeline triggered..."}

    GW->>L2: router.invoke({messages, ...})
    L2->>L2: evaluate_intent -> guardrail_check
    alt is_safe == False
        L2-->>GW: blocked_reason
        GW-->>User: SSE {"event": "error", "data": "⛔ Pipeline blocked..."}
    else is_safe == True
        GW-->>User: SSE {"event": "status", "data": "Intent recognized..."}
        GW->>L4: build_compliance_crew(query, scenario).kickoff()
        loop Sequential Tasks (YAML crew_tasks)
            L4->>L3: query_enterprise_knowledge(question)
            L3-->>L4: Top-k raw document chunks (retriever.retrieve)
        end
        L4-->>GW: draft_report
        GW-->>User: SSE {"event": "draft", "data": draft_report}

        GW->>L5: run_adversarial_sandbox(draft_report, query, scenario)
        L5->>L5: RoundRobinGroupChat (Evaluator <-> Defender)
        L5->>L5: Grounded Final Editor Rewrite + Language Alignment
        L5-->>GW: final_report

        GW-->>User: SSE {"event": "final", "data": final_report}
        API->>DB: update_session_history(session_id, user + final_report)
    end
```

---

## 3. The 5-Layer Multi-Orchestrator Architecture

### Layer 1: API & Enterprise Gateway (`src/api/` & `src/gateway.py`)
- **Frameworks:** FastAPI + SSE-Starlette + SQLAlchemy (SQLite) + Microsoft Semantic Kernel.
- **Two Entry Points:**
  1. **HTTP / SSE Service (`src/api/main.py`):** Exposes `/chat` (synchronous), `/chat/stream` (SSE async generator via `run_pipeline_stream`), `/api/parse_document`, and `/api/documents/*`. Protected by `X-API-Key` (`src/api/auth.py`). Persists multi-turn conversation state in SQLite (`sessions` table).
  2. **Enterprise Plugin Gateway (`src/gateway.py`):** Wraps the synchronous pipeline inside `CompliancePlugin.run_full_compliance_pipeline` as a `@kernel_function` registered on a Semantic Kernel `Kernel`, allowing enterprise apps or CLI runs (`python -m src.gateway`) to trigger the flow via `FunctionChoiceBehavior.Auto()`.
- **Provider Routing:** `main()` in `src/gateway.py` connects Semantic Kernel to NVIDIA NIM (`https://integrate.api.nvidia.com/v1`) or Groq (`https://api.groq.com/openai/v1`, also used as fallback if `LLM_PROVIDER=GOOGLE_AI`).

### Layer 2: State Machine & Guardrails (`src/routing.py`)
- **Framework:** LangGraph (`StateGraph(AgentState)`) + LangChain (`ChatOpenAI`).
- **Graph Topology:** `START → evaluate → guardrails → END`.
- **State (`AgentState`):** `messages`, `intent`, `is_safe`, `language`, `query`, `blocked_reason`.
- **Nodes:**
  - `evaluate_intent`: Classifies incoming payloads into `compliance_audit`, `general_query`, `policy_update`, or `data_request` at `temperature=0.0`.
  - `guardrail_check`: Zero-temperature safety classifier returning `SAFE` or `UNSAFE`. Instructed to block PII (names, CURP, RFC, addresses), credentials, API keys, and disallowed/offensive content before downstream agents ever see the payload.

### Layer 3: Cloud Data Engine & Ingestion (`src/ingestion.py`, `src/parsers/`, `src/embeddings/`)
Layer 3 is selectable via `LAYER3_CONFIG` (`A`, `B`, or `C` in `src/config.py`):

| Mode | Parser | Embeddings | Vector Store | Deduplication / Caching |
| :--- | :--- | :--- | :--- | :--- |
| **`CONFIG_A`** *(default)* | LlamaIndex `SimpleDirectoryReader` → LlamaCloud server-side parsing | Managed by LlamaCloud | `LlamaCloudIndex` (hybrid dense + sparse, `alpha=0.7`, reranking enabled) | Checks `list_pipeline_documents` before `upsert_batch_pipeline_documents` |
| **`CONFIG_B`** | `LlamaParseDocumentLoader` (`cost_effective`, `agentic`, `agentic_plus`) | `GoogleAIEmbedModel` (`gemini-embedding-001`, 3072-dim, batched) | Pinecone Serverless (`aws` / `us-east-1`, `cosine`) | Local `<dir>/.llamaparse_cache/<file>.md` + multi-key rotation & RPM throttling |
| **`CONFIG_C`** | `LlamaParseDocumentLoader` | `OllamaEmbedding` (`nomic-embed-text`) | Pinecone Serverless | Local `<dir>/.llamaparse_cache/<file>.md` |

- **Retrieval Optimization (`src/crew_analysis.py`):** The CrewAI tool `query_enterprise_knowledge` calls `query_engine.retriever.retrieve(question)` (`similarity_top_k=5`) directly instead of `query_engine.query()`, bypassing an extra LlamaIndex synthesis LLM round-trip and handing raw source chunks directly to specialist agents.

### Layer 4: Role-Based Execution Workforce (`src/crew_analysis.py`)
- **Framework:** CrewAI (`Process.sequential`).
- **Dynamic Compilation:**
  - `_build_agents()` reads `crew_agents` from the active YAML file (`RAGConfig.from_env(scenario=scenario)`), attaching `query_enterprise_knowledge` with `allow_delegation=False` and `max_iter=3`.
  - `_build_tasks()` reads `crew_tasks`, resolves `context_task_ids` dependencies, and injects `{user_query}` into `description` and `expected_output`.
- **Supported LLM Providers (`_build_llm`):**
  - `GROQ`: `groq/<model>`
  - `NVIDIA`: `openai/<model>` via `https://integrate.api.nvidia.com/v1`
  - `GOOGLE_AI`: `gemini/<model>` via LiteLLM

### Layer 5: Adversarial Validation Sandbox (`src/debate.py`)
- **Framework:** Microsoft AutoGen v0.4 (`autogen-agentchat` + `OpenAIChatCompletionClient`).
- **Two-Stage Validation:**
  1. **Adversarial Debate:** `RoundRobinGroupChat` pairs the scenario's `evaluator_name` and `defender_name` (`MAX_DEBATE_TURNS = 1`, `MaxMessageTermination(2)`) against `{crewai_draft}` and `{user_query}` to surface legal, compliance, or logical flaws.
  2. **Grounded Final Editor Rewrite:** A final `client.create()` pass merges valid debate critiques into the original CrewAI draft under two strict constraints:
     - **Anti-hallucination rule:** Any recommendation requesting policies or timelines absent from the draft must be ignored.
     - **Language alignment:** Rewrites the entire final deliverable in the primary language of the user's query.

---

## 4. Configured Models & Providers

Defaults defined in `src/config.py` (all overridable via `LLM_PROVIDER` and `LLM_MODEL` in `.env`):

| Provider (`LLM_PROVIDER`) | Default Model (`LLM_MODEL`) | API Base / SDK |
| :--- | :--- | :--- |
| `GROQ` *(default)* | `llama-3.3-70b-versatile` | `https://api.groq.com/openai/v1` |
| `NVIDIA` | `nvidia/nemotron-3-ultra-550b-a55b` | `https://integrate.api.nvidia.com/v1` |
| `GOOGLE_AI` | `models/gemma-4-31b-it` | `https://generativelanguage.googleapis.com/v1beta/openai/` (CrewAI/AutoGen; Layer 1/2 fall back to Groq) |

**Embeddings & Parsing:**
- **Embeddings (`CONFIG_B`):** `gemini-embedding-001` (3072 dimensions, `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY` task types, batched in groups of 5, default 14 RPM cap, multi-key rotation via `GOOGLE_GENAI_API_KEYS`).
- **Embeddings (`CONFIG_C`):** Ollama `nomic-embed-text`.
- **Parser:** LlamaParse (`cost_effective`, `agentic`, or `agentic_plus`).

---

## 5. Key Architectural Trade-offs

1. **Sequential CrewAI + Bounded AutoGen Turns (`MAX_DEBATE_TURNS = 1`):** Keeps total latency and token usage within free-tier rate limits (e.g., Groq 30 RPM) while preserving a deterministic critique-and-rewrite safety net.
2. **Retriever-Only RAG Tooling:** Returning raw chunks from Layer 3 rather than pre-summarized answers reduces hallucination drift and saves 1 LLM call per knowledge base lookup.
3. **YAML-Driven Multi-Tenancy by Instantiation:** Because domain logic lives in `configs/*.yaml`, each deployment can run a dedicated persona/index without branching the Python codebase.
