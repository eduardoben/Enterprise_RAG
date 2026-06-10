# Conversational Multi-Agent RAG Pipeline

This repository implements a **Conversational Multi-Agent RAG Pipeline** designed to answer user questions using an advanced multi-orchestrator architecture. It combines the rigorous analytical power of **CrewAI** with the adversarial stress-testing of **AutoGen** to deliver highly accurate, enterprise-compliant responses.

The pipeline is completely dynamic. You can easily switch between LLM Providers (NVIDIA NIM, Groq, Google AI) and Vector Databases (LlamaCloud, Pinecone) using simple `.env` variables.

## 🏗️ The 5-Layer Architecture

1. **Layer 1: Enterprise Gateway** (`FastAPI` + `Semantic Kernel`) - The central entry point. Processes incoming chats, injects the user's specific query into the pipeline, and manages SSE streaming to the frontend.
2. **Layer 2: Router & Guardrails** (`LangGraph`) - Validates safety by classifying intent and rejecting PII or disallowed content before the agents ever see the payload.
3. **Layer 3: Data Engine & Ingestion** (`LlamaIndex` + `LlamaCloud`) - Connects to your configured vector store (e.g. LlamaCloud Native Pipeline or Pinecone) and acts as the retrieval oracle for the agents.
4. **Layer 4: Analysis Workforce** (`CrewAI`) - A specialized team of agents (e.g., HR Auditor and Employee Relations) that actively search the knowledge base to answer the user's exact query and draft an initial response.
5. **Layer 5: Adversarial Sandbox** (`AutoGen v0.4`) - A multi-agent debate (e.g., Corporate Lawyer vs. HR Specialist) that stress-tests the CrewAI draft to ensure legal compliance and accuracy before the final answer is shown to the user.

## ⚙️ Configuration & Features

The system separates the **FastAPI Engine** (`src/`) from the **Domain Logic** (`configs/`). 
This means you can change the entire persona of the RAG system just by writing a new YAML file.

### 1. Dynamic LLM Selection
The entire system seamlessly respects the `LLM_PROVIDER` in your `.env` file across all 5 layers:
- `LLM_PROVIDER=NVIDIA` (Mistral, Llama 3.1)
- `LLM_PROVIDER=GROQ` (Llama 3.3)
- `LLM_PROVIDER=GOOGLE_AI` (Gemma 4)

### 2. LlamaCloud Support
Set `LAYER3_CONFIG=A` in your `.env` to fully offload parsing, embeddings, and vectorization to LlamaCloud. The pipeline will automatically deduplicate files and sync them to your cloud pipeline.

### 3. Conversational Context Injection
Unlike static auditing scripts, this system passes the `{user_query}` directly into the CrewAI tasks and AutoGen prompts, forcing the agents to dynamically answer exactly what the user asked while still maintaining their adversarial guardrails.

## 🚀 Quick Start

### 1. Environment Setup

Copy `.env.example` to `.env` and fill out your keys. Make sure your `.env` is structured with the new required configurations:

```env
LAYER3_CONFIG=A
CLIENT_CONFIG_PATH=configs/default_client.yaml

LLM_PROVIDER=NVIDIA
LLM_MODEL=meta/llama-3.1-70b-instruct

# Add your specific keys (NVIDIA_API_KEY, GROQ_API_KEY, LLAMAINDEX_API_KEY, etc.)
```

### 2. Local Python Deployment

```bash
# 1. Install dependencies
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. Start the FastAPI Backend
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir src

# 3. Start the Frontend Web App (In a new terminal)
cd frontend
npm install
npm run dev
```

### 3. Usage
Navigate to the frontend URL (typically `http://localhost:5173`) and upload your enterprise PDFs (e.g., HR Manuals). Once ingested into LlamaCloud, open the chat interface and ask a specific question:
* *"What is the exact onboarding procedure for new hires?"*

Watch the terminal as the Semantic Kernel routes the query, CrewAI searches the LlamaCloud index for the answer, and AutoGen debates the legal compliance of the response!

## 📖 Additional Documentation

### Available RAG Skills (Configs)
You can entirely change the system's purpose by pointing `CLIENT_CONFIG_PATH` to any of these files:
- **`configs/conversational_rag.yaml`**: Advanced HR Q&A Platform.
- **`configs/compliance_auditor.yaml`**: Strict enterprise policy auditor.
- **`configs/document_robustness_checker.yaml`**: Structural and factual document stress-tester.
- **`configs/cross_border_resolver.yaml`**: International tax and jurisdictional legal analyzer.
- **`configs/incident_investigator.yaml`**: Triage and policy enforcer for internal security incidents.
- **`configs/hr_domain_config.yaml`**: Administrative HR policy and talent management handler.
- **`configs/contract_negotiator.yaml`**: Contract terms and negotiation strategy analyzer.
- **`configs/domain_template_v1.yaml`**: Generic boilerplate template to create your own skill.

### Core Modules
- **`src/gateway.py`**: The central orchestrator logic.
- **`src/crew_analysis.py`**: Contains the raw retriever tool that fetches full document chunks for the agents.
