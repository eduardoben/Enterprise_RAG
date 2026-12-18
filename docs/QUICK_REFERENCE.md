# Enterprise RAG — Quick Reference

## Module & File Map

| Component | Purpose | Location |
| :--- | :--- | :--- |
| **Config Loader** | Env vars, provider enums, YAML scenario loader | [`src/config.py`](../src/config.py) |
| **Gateway (L1)** | Semantic Kernel plugin + SSE `run_pipeline_stream()` | [`src/gateway.py`](../src/gateway.py) |
| **FastAPI App (L1)** | REST/SSE endpoints, auth, SQLite session state | [`src/api/main.py`](../src/api/main.py) |
| **Router (L2)** | LangGraph intent classifier & PII guardrails | [`src/routing.py`](../src/routing.py) |
| **Data Engine (L3)** | LlamaCloud (`A`) / LlamaParse + Pinecone (`B`, `C`) | [`src/ingestion.py`](../src/ingestion.py) |
| **Parser (L3)** | LlamaParse wrapper with `.llamaparse_cache/` | [`src/parsers/llamaparse_loader.py`](../src/parsers/llamaparse_loader.py) |
| **Embeddings (L3)** | Google AI batched embeddings + key rotation | [`src/embeddings/google_embeddings.py`](../src/embeddings/google_embeddings.py) |
| **Workforce (L4)** | Dynamic CrewAI agents, sequential tasks, retriever tool | [`src/crew_analysis.py`](../src/crew_analysis.py) |
| **Sandbox (L5)** | AutoGen v0.4 debate + grounded editor rewrite | [`src/debate.py`](../src/debate.py) |
| **Scenarios** | 9 YAML domain configurations | [`configs/`](../configs/) |
| **Frontend** | React 19 + TypeScript + Tailwind + i18next UI | [`frontend/`](../frontend/) |
| **Tests** | End-to-end integration test runner | [`tests/test_integration.py`](../tests/test_integration.py) |

---

## Common Commands

```bash
# Start FastAPI backend
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir src

# Start React frontend (dev server on :5173)
cd frontend && npm run dev

# Build & lint frontend
cd frontend && npm run build && npm run lint

# Run Semantic Kernel CLI Gateway
python -m src.gateway

# Run integration tests
python -m tests.test_integration

# List Google AI embedding models
python -m examples.check_models

# Run Docker Compose stack
docker-compose up --build client_default
```

---

## Layer 3 Mode Cheat Sheet (`LAYER3_CONFIG`)

| Value | Ingestion & Storage | Required Keys |
| :--- | :--- | :--- |
| `A` *(default)* | LlamaCloud Managed Pipeline (`LlamaCloudIndex`, hybrid + rerank) | `LLAMAINDEX_API_KEY` |
| `B` | LlamaParse + Google `gemini-embedding-001` (3072-dim) + Pinecone | `LLAMAINDEX_API_KEY`, `GOOGLE_GENAI_API_KEY` (or `GOOGLE_GENAI_API_KEYS`), `PINECONE_API_KEY` |
| `C` | LlamaParse + Ollama `nomic-embed-text` + Pinecone | `LLAMAINDEX_API_KEY`, `PINECONE_API_KEY`, local Ollama |

---

## YAML Scenario Contract (`configs/*.yaml`)

```yaml
client_name: "Scenario Display Name"
gateway:
  prompt: "..."
crew_agents:
  - id: primary_analyst
    role: "..."
    goal: "..."
    backstory: "..."
crew_tasks:
  - id: task_1
    assigned_agent_id: primary_analyst
    context_task_ids: []
    description: "... {user_query} ..."
    expected_output: "..."
autogen:
  evaluator_name: "Evaluator"
  evaluator_system: "..."
  defender_name: "Defender"
  defender_system: "..."
  task_prompt: "... {user_query} ... {crewai_draft} ..."
```

---

## Related Docs

- [README.md](../README.md) — Project overview & quick start
- [AGENTS.md](../AGENTS.md) — AI agent guide & codebase invariants
- [ARCHITECTURE.md](ARCHITECTURE.md) — 5-layer architecture & sequence diagrams
- [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md) — Full API, SSE & environment variable reference
- [CLIENT_ONBOARDING.md](CLIENT_ONBOARDING.md) — Scenario creation & Cloud Run deployment
