# Client Onboarding & Customization Guide

This guide explains how operations teams and engineers customize **Enterprise_RAG** for new business domains using YAML configurations—without modifying the Python orchestration core (`src/`).

---

## Phase 1: Creating & Deploying a Domain Scenario (Operations)

### Step 1: Create the Scenario YAML
Copy the boilerplate template into a new file inside `configs/`:

```bash
cp configs/domain_template_v1.yaml configs/my_new_client.yaml
```

Customize the five required top-level blocks in `configs/my_new_client.yaml`:
- **`client_name`**: Human-readable scenario name injected into the Layer 2 intent classifier prompt (`src/routing.py`).
- **`gateway.prompt`**: Executive instruction used when running the CLI Semantic Kernel gateway (`python -m src.gateway`).
- **`crew_agents`**: List of specialist agents (`id`, `role`, `goal`, `backstory`). Every agent receives the `Query Enterprise Knowledge Base` tool automatically.
- **`crew_tasks`**: Sequential tasks (`id`, `assigned_agent_id`, optional `context_task_ids`, `description`, `expected_output`). Include `{user_query}` where the user's question or uploaded document text should be injected.
- **`autogen`**: Adversarial debate pair (`evaluator_name`, `evaluator_system`, `defender_name`, `defender_system`, `task_prompt`). Use `{crewai_draft}` and `{user_query}` placeholders inside `task_prompt`.

> **UI Tip:** You can prototype and validate YAML syntax in the frontend via the **New** button (`NewScenarioModal`), then save the validated YAML into `configs/<scenario_key>.yaml` on the backend so `RAGConfig.from_env(scenario=...)` can load it persistently.

### Step 2: Configure Environment Variables
Copy `.env.example` to `.env` and point `CLIENT_CONFIG_PATH` to your YAML file:

```env
CLIENT_CONFIG_PATH=configs/my_new_client.yaml
LAYER3_CONFIG=A
LLM_PROVIDER=GROQ
RAG_API_KEY=your_secure_api_key_here
GROQ_API_KEY=gsk_...
LLAMAINDEX_API_KEY=llx-...
```

### Step 3: Local Verification (Docker Compose)
```bash
docker-compose up --build client_default
```
Once running on port `8000`:
- **Swagger UI:** `http://localhost:8000/docs`
- **Fallback HTML Chat:** `http://localhost:8000/ui/index.html`
- **SSE Endpoint:** `POST http://localhost:8000/chat/stream` with header `X-API-Key: <RAG_API_KEY>` and body `{"message": "...", "scenario": "my_new_client"}`

### Step 4: Containerized Production Deployment (e.g., Google Cloud Run)
Before building a production container image:
- Ensure `data/` remains **excluded** (keep `COPY data/ ./data/` out of `Dockerfile` and maintain `.dockerignore` so private documents and `rag_sessions.db` are never baked into images).
- Pass secrets via secret manager / environment flags rather than `.env` files inside the image.

Example Google Cloud Run deployment:
```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/rag-client-api

gcloud run deploy rag-client-api \
  --image gcr.io/YOUR_PROJECT_ID/rag-client-api \
  --set-env-vars CLIENT_CONFIG_PATH=configs/my_new_client.yaml,LAYER3_CONFIG=A,LLM_PROVIDER=GROQ \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated
```
*(Configure `RAG_API_KEY`, `GROQ_API_KEY`, `LLAMAINDEX_API_KEY`, and any Layer 3 keys via `--set-secrets` or `--set-env-vars`.)*

---

## Phase 2: How the YAML Templating Engine Works (Engineering)

### 1. Configuration Resolution (`src/config.py`)
When `RAGConfig.from_env(scenario=...)` executes:
- If `scenario` is passed (for example via `ChatRequest.scenario`), it resolves `configs/<scenario>.yaml`.
- Otherwise, it reads `CLIENT_CONFIG_PATH` (defaulting to `configs/conversational_rag.yaml`).
- `yaml.safe_load()` parses the file into `config.client_config`.

### 2. Dynamic Layer 4 Compilation (`src/crew_analysis.py`)
- `_build_agents(llm, config)` iterates over `crew_agents`, instantiating `crewai.Agent` objects keyed by `id` (`max_iter=3`, `allow_delegation=False`, tool=`query_enterprise_knowledge`).
- `_build_tasks(agents_dict, config, query)` iterates over `crew_tasks`, links `context_task_ids` to previously built `Task` instances, and replaces `{user_query}` in `description` and `expected_output`.

### 3. Dynamic Layer 5 Adversarial Debate (`src/debate.py`)
- `_get_autogen_config(scenario)` extracts the `autogen` block.
- Instantiates two `AssistantAgent` instances (`evaluator_name`, `defender_name`) inside an AutoGen v0.4 `RoundRobinGroupChat` (`MAX_DEBATE_TURNS = 1`).
- Replaces `{crewai_draft}` and `{user_query}` in `task_prompt`, runs the debate stream, and executes a final grounded `client.create()` rewrite step that applies valid feedback without inventing ungrounded facts and aligns output language with the user's query.
