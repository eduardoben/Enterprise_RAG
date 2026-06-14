# Client Onboarding & Customization Guide

This guide is designed to help teams rapidly deploy the Multi-Agent RAG Pipeline for new clients. It is split into two phases: **Phase 1** provides straightforward, copy-paste instructions for operational teams to spin up new clients, while **Phase 2** details the underlying code architecture for engineers.

---

## Phase 1: Quick Customization & Deployment (Operations)

To launch a new instance of the architecture for a client, you **do not need to write any Python code**. The entire system is controlled by YAML configurations.

### Step 1: Create the Client Configuration

1. Copy the default template:
   ```bash
   cp configs/default_client.yaml configs/my_new_client.yaml
   ```
2. Open `configs/my_new_client.yaml` and customize the text:
   - **`gateway.prompt`**: The main directive sent to the system.
   - **`crew_agents`**: Change the roles, goals, and backstories for the CrewAI extraction agents.
   - **`crew_tasks`**: Change the descriptions and expected outputs.
   - **`autogen`**: Modify the system instructions for the final debate phase.

### Step 2: Set Up Environment Variables

Create a `.env` file in the root directory. Make sure you point the `CLIENT_CONFIG_PATH` to the YAML file you just created.

```env
CLIENT_CONFIG_PATH=configs/my_new_client.yaml
PINECONE_CREW_INDEX_NAME=my-new-client-knowledge

# API Keys
RAG_API_KEY=your_secure_api_key_here
LLAMAINDEX_API_KEY=llx-...
GOOGLE_GENAI_API_KEY=AIza...
PINECONE_API_KEY=pc-...
GROQ_API_KEY=gsk_...

# Optional Performance Controls
RAG_FREE_TIER_MODE=true
RAG_ENABLE_DEDUP=true
LLAMAPARSE_TIER="cost_effective"
```

### Step 3: Local Testing (Docker Compose)

Before deploying to the cloud, verify that your client configuration works locally.

1. Ensure Docker Desktop is running.
2. Build and run the specific client container:
   ```bash
   docker-compose up --build client_default
   ```
3. The API will start on port 8000. You can interact with it in three ways:
   - **Swagger Docs:** `http://localhost:8000/docs`
   - **Chat UI:** `http://localhost:8000/ui/index.html` (Enter your `RAG_API_KEY` to test the streaming pipeline).
   - **REST API:** POST to `http://localhost:8000/chat/stream` with headers `{"X-API-Key": "your_key"}`.

### Step 4: Production Deployment (Google Cloud Run Serverless)

Because the application is completely containerized and stateless, deploying to a Serverless platform like Google Cloud Run is the most cost-effective and scalable approach (scaling to zero when not in use).

1. **Authenticate with Google Cloud:**
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```
2. **Build and push the Docker image:**
   ```bash
   gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/rag-client-api
   ```
3. **Deploy to Cloud Run:**
   ```bash
   gcloud run deploy rag-client-api \
     --image gcr.io/YOUR_PROJECT_ID/rag-client-api \
     --set-env-vars CLIENT_CONFIG_PATH=configs/my_new_client.yaml,RAG_API_KEY=super_secret,GROQ_API_KEY=gsk_... \
     --platform managed \
     --region us-central1 \
     --allow-unauthenticated
   ```
*(Note: Be sure to pass all required API keys from your `.env` to the `--set-env-vars` flag).*

---

## Phase 2: Deep Architecture & Inner Workings (Engineering)

This section explains how the templating engine processes the YAML files to dynamically inject behaviors into the orchestrator frameworks.

### The Templating Engine & API (`src/config.py` & `src/api/main.py`)

The core of the templating system resides in the `RAGConfig` class. When the system initializes, `RAGConfig.from_env()` reads the `CLIENT_CONFIG_PATH` environment variable.
It uses `pyyaml` to parse the file into a Python dictionary, which is attached to the config object as `client_config`.

The system is exposed via **FastAPI** (`src/api/main.py`), utilizing SQLite + SQLAlchemy to maintain state across requests. Authentication is handled via the `X-API-Key` header mapped to `RAG_API_KEY`.

### Dynamic Layer 4: CrewAI (`src/crew_analysis.py`)

In traditional CrewAI setups, `Agent` and `Task` objects are hardcoded in Python. To make the architecture scalable:
1. `_build_agents(llm, config)` iterates through the `crew_agents` list in the YAML. It dynamically instantiates `Agent` objects and maps them to a dictionary using their `id`.
2. `_build_tasks(agents_dict, config)` iterates through the `crew_tasks` list. It assigns the dynamically created agents to their respective tasks using the `assigned_agent_id` reference.
3. The engine automatically links sequential contexts using the `context_task_ids` array from the YAML.

### Dynamic Layer 5: AutoGen (`src/debate.py`)

AutoGen relies heavily on highly specific system messages to dictate the rules of the debate.
1. `_get_autogen_config()` fetches the `autogen` dictionary from the active YAML config.
2. The `AssistantAgent` constructors dynamically pull their `system_message` strings from the configuration rather than hardcoded global variables.
3. The initial trigger prompt (`task_prompt`) is constructed using string replacement (`{crewai_draft}`), allowing the Operations team to define exactly how the AutoGen debate begins without touching the execution logic.

### Modularity and Future Scaling

By decoupling the LLM calls (Groq API, Google API) from the business logic (YAML), this architecture supports **Multi-Tenancy via Instantiation**:
- You can host 50 different clients by deploying 50 Cloud Run containers, each referencing a different YAML file and isolated Vector Index.
- Updating the base Python engine (e.g., upgrading to a new LangGraph version) automatically applies the upgrade to all clients upon rebuilding the Docker image, without overwriting their custom prompts.
