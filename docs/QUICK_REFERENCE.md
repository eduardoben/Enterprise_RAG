# RAG System: Quick Reference

## What's New

| Component | What | Where |
|-----------|------|-------|
| **Gateway** | Semantic Kernel orchestration | `src/gateway.py` |
| **Router** | LangGraph State Machine | `src/routing.py` |
| **Parser** | Layout-aware PDF/DOCX/CSV parsing | `src/parsers/llamaparse_loader.py` |
| **Embeddings** | Google AI batch embeddings | `src/embeddings/google_embeddings.py` |
| **Pipeline** | Batched ingestion flow | `src/ingestion.py` |
| **Tracker** | Document deduplication | `src/document_tracker.py` |
| **CrewAI** | Role-based specialist tasks | `src/crew_analysis.py` |
| **AutoGen** | Adversarial Debate loop | `src/debate.py` |
| **Configs** | 8 Domain-specific Skills | `configs/*.yaml` |
| **Tests** | Validation test suite | `tests/test_integration.py` |
| **Examples** | Usage demonstrations | `examples/examples.py` |

## Quick Start

### 1. Verify Setup
```bash
python -m tests.test_integration
# Expected: All tests pass ✓
```

### 2. Add PDFs
```bash
mkdir -p data
# Copy your PDFs to ./data/
```

### 3. Run Ingestion (Layer 3)
```python
from src.ingestion import build_ingestion_pipeline
index = build_ingestion_pipeline()
```

### 4. Run Full Pipeline (Layer 1 Gateway)
```bash
python -m src.gateway
```

## Configuration

### Default Configuration
```python
# Automatic - uses free tier services
from src.ingestion import build_ingestion_pipeline
index = build_ingestion_pipeline(data_dir="./data")
```

### Custom Config
```python
from src.config import RAGConfig, ParserType, EmbeddingProvider

config = RAGConfig(
    parser=ParserType.LLAMAPARSE,
    embeddings=EmbeddingProvider.GOOGLE_AI
)
```

## Costs
- **Groq Cloud (LLM)**: Free tier (llama-3.1-8b, llama-3.3-70b)
- **LlamaParse**: 10,000 free credits/month (~2,000 PDFs)
- **Google Embeddings**: 100,000 free tokens/month
- **Total**: **$0/month**

## Key Models
- **Gateway / Router LLM**: `llama-3.1-8b-instant`
- **Agents LLM**: `llama-3.3-70b-versatile`
- **Embeddings**: `models/gemini-embedding-001` (3072-dim)
- **Parser**: LlamaParse API (layout-aware)
- **Storage**: Pinecone Serverless (managed vector index)

## API Keys Required
```env
LLAMAINDEX_API_KEY=llx-...
GOOGLE_GENAI_API_KEY=...
GROQ_API_KEY=gsk_...
```

Also required for vector storage:
```env
PINECONE_API_KEY=...
PINECONE_INDEX_NAME=compliance-docs
PINECONE_CREW_INDEX_NAME=enterprise-knowledge

# Optional configurations
RAG_FREE_TIER_MODE=true
RAG_ENABLE_DEDUP=true
LLAMAPARSE_TIER="cost_effective"
```

## File Structure
```text
├── src/
│   ├── config.py                   ← Configuration
│   ├── gateway.py                  ← Enterprise Gateway
│   ├── routing.py                  ← Router
│   ├── ingestion.py                ← Batched Ingestion Pipeline
│   ├── document_tracker.py         ← Deduplication tracker
│   ├── crew_analysis.py            ← CrewAI workforce
│   ├── debate.py                   ← AutoGen adversarial
│   ├── parsers/llamaparse_loader.py← PDF parsing
│   └── embeddings/google_embeddings.py ← Embeddings
├── tests/test_integration.py       ← Integration Tests
├── examples/examples.py            ← Examples
├── ARCHITECTURE.md                 ← Architecture Docs
└── INTEGRATION_GUIDE.md            ← Full setup docs
```

## Common Tasks

### Check Embedding Dimension
```python
from src.embeddings.google_embeddings import GoogleAIEmbedModel
model = GoogleAIEmbedModel()
print(model.embed_dim)  # 3072
```

### Direct Document Parsing
```python
from src.parsers.llamaparse_loader import LlamaParseDocumentLoader
loader = LlamaParseDocumentLoader()
docs = loader.load_data("./data")
```

### List Available Google AI Models
```bash
python -m examples.check_models
```

## Status

✓ All orchestrator components integrated
✓ All tests passing
✓ Production ready
✓ Zero cost operation
