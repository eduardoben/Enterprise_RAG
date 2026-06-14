# RAG System Integration Guide

![Cloud-First Free-Tier Enterprise Agentic Architecture](image.png)

## Overview

This Multi-Agent RAG system leverages **Groq Cloud** for high-speed inference, **LlamaParse** for layout-aware PDF parsing, and **Google AI Studio** for native text embeddings. The architecture operates entirely on a **zero-cost** cloud tier.

### Cost Breakdown & Quota Safety
- **Groq Cloud API**: Free tier (30 RPM per model)
- **LlamaParse**: 10,000 free credits/month (sufficient for ~2000 complex PDFs)
- **Google AI Embeddings**: 100,000 tokens/month free tier
- **Pinecone Serverless**: Managed vector index (serverless free tier)
- **Total Monthly Cost**: $0
*(Note: Built-in document deduplication, batched embeddings, and rate-limiting ensure you never hit API quotas or waste LlamaParse credits).*

## Components

### 1. **API & Enterprise Gateway** (`src/api/main.py` & `src/gateway.py`)
- Exposes a FastAPI application with synchronous and Server-Sent Events (SSE) streaming endpoints.
- Maintains session history securely via SQLite.
- Wraps the entire multi-agent flow as a Semantic Kernel plugin via an async generator.

### 2. **State Machine Router** (`src/routing.py`)
- LangGraph-based router that evaluates the intent of queries.
- Runs inputs through a guardrail to enforce PII/security checks.

### 3. **Data Engine & Ingestion Pipeline** (`src/ingestion.py` & `src/document_tracker.py`)
- Intelligent document deduplication using SHA-256 manifest to skip unchanged files.
- Integrates `LlamaParseDocumentLoader` to handle complex PDF, DOCX, and CSV layouts into clean Markdown. Support multiple quality tiers (`cost_effective`, `agentic`, `agentic_plus`).
- Embeds documents in batches and upserts to Pinecone.

### 4. **Google AI Embeddings** (`src/embeddings/google_embeddings.py`)
- Generates 3072-dimensional dense vectors using `gemini-embedding-001`.
- Native batch embedding with configurable RPM rate limiting and exponential back-off to stay within free-tier quotas.

### 5. **Agentic Workforces** (`src/crew_analysis.py` & `src/debate.py`)
- CrewAI agents extract facts and generate draft reports.
- AutoGen agents run adversarial stress-tests to finalize the report.

## Setup Instructions

### 1. Install Dependencies
```bash
python -m venv .rag_env
.rag_env\Scripts\activate     # On Windows
# source .rag_env/bin/activate # On Mac/Linux

pip install -r requirements.txt
pip install pinecone-client llama-parse autogen-agentchat~=0.4 autogen-ext[openai]~=0.4 crewai[tools] langgraph fastapi uvicorn sqlalchemy sse-starlette
```

### 2. Configure API Keys
Update `.env` with your API keys, Pinecone settings, and performance configs:

```env
RAG_API_KEY=your_secure_api_key_here
LLAMAINDEX_API_KEY=llx-...
GOOGLE_GENAI_API_KEY=AIza...
PINECONE_API_KEY=pc-...
GROQ_API_KEY=gsk_...
PINECONE_INDEX_NAME=enterprise-index
LAYER3_CONFIG=A
CLIENT_CONFIG_PATH=configs/default_client.yaml

# Optional Performance & Quota Controls (defaults shown)
RAG_FREE_TIER_MODE=true
RAG_ENABLE_DEDUP=true
LLAMAPARSE_TIER="cost_effective"
```

### 3. Prepare PDF Data
```bash
mkdir -p data
# Place your PDF files in ./data/
```

### 4. Run Ingestion (Populating Knowledge Base)
```python
from src.ingestion import build_ingestion_pipeline

# Automatic: Uses LlamaParse + Google AI
index = build_ingestion_pipeline(data_dir="./data")
```

### 5. Run the End-to-End API
```bash
uvicorn src.api.main:app --host 0.0.0.0 --port 8000
```
Then navigate to http://localhost:8000/ui/index.html to test the UI.

## Testing

Run the integration tests:
```bash
python -m tests.test_integration
```

Expected output:
```
✓ PASS: Imports
✓ PASS: Configuration
✓ PASS: Google Embeddings
✓ PASS: LlamaParse Loader
✓ PASS: Full Pipeline
✓ All tests passed!
```

## API Keys

### Get Groq API Key
1. Go to https://console.groq.com/
2. Sign up / Log in
3. Go to API Keys and create a new key
4. Add to `.env`: `GROQ_API_KEY=...`

### Get LlamaParse API Key
1. Go to https://cloud.llamaindex.ai/
2. Sign up / Log in
3. Get your API key from the dashboard
4. Add to `.env`: `LLAMAINDEX_API_KEY=...`

### Get Google API Key (for embeddings)
1. Go to https://ai.google.dev/
2. Click "Get API Key"
3. Create a new API key
4. Add to `.env`: `GOOGLE_GENAI_API_KEY=...`

## Troubleshooting

### "ModuleNotFoundError"
- Make sure you are running commands with `python -m src.<module>` or from inside your activated virtual environment (`.rag_env\Scripts\python.exe`).

### "API key not found"
- Check `.env` file exists in working directory.

### "Rate Limit Exceeded"
- Groq's free tier has a 30 RPM limit. Wait a minute and try again.

## Support

- **LlamaParse Docs**: https://docs.llamaindex.ai/en/stable/modules/data_loaders/parsers/llamaparse.html
- **Google AI Docs**: https://ai.google.dev/tutorials/python_quickstart
- **CrewAI**: https://docs.crewai.com/
- **AutoGen**: https://microsoft.github.io/autogen/0.2/
