# Architecture Overview

This project implements a multi-orchestrator, 5-layer Retrieval-Augmented Generation (RAG) and Multi-Agent pipeline serving as a standardized, domain-agnostic enterprise template. It runs 100% on cloud APIs.

Instead of forcing frameworks to compete, they are stacked modularly based on their distinct production strengths, running entirely on a zero-cost cloud ecosystem.

---

## 🏗️ The 5-Layer Multi-Orchestrator Architecture

### Layer 1: API & Enterprise Gateway
- **Framework**: FastAPI + Semantic Kernel + SQLAlchemy (SQLite)
- **Role**: Serves as the central executive interface, exposing the system securely via `X-API-Key` authentication. It maintains session history with SQLite and provides real-time Server-Sent Events (SSE) streaming of the multi-agent pipeline. Wraps the multi-agent system as a native enterprise plugin.
- **Model Used**: Groq Cloud `llama-3.1-8b-instant` (via OpenAI-compatible endpoint)
- **Tools**: `run_pipeline_stream` (Streaming Async Generator), `CompliancePlugin.run_full_compliance_pipeline`

### Layer 2: State Machine & Router
- **Framework**: LangChain / LangGraph
- **Role**: Evaluates user intent, validates safety via PII/guardrail checks, and deterministically routes the payload downstream.
- **Model Used**: Groq Cloud `llama-3.1-8b-instant`
- **Nodes/Tools**: `evaluate_intent`, `guardrail_check`

### Layer 3: Cloud Data Engine & Ingestion
- **Framework**: LlamaIndex + LlamaParse Cloud
- **Role**: Parses complex, layout-heavy corporate PDFs, DOCX, and CSVs, converting them into a semantic vector index stored in Pinecone Serverless. Features intelligent document deduplication and batched rate-limited embeddings to safely maximize free-tier quotas.
- **Model Used (Embeddings)**: Google AI Studio `gemini-embedding-001` (3072-dimensional vectors, batched)
- **Tools/Providers**: Pinecone Serverless (Storage), LlamaParse (Layout-aware Document Loader), DocumentTracker (SHA-256 Manifest)

### Layer 4: Role-Based Execution Workforce
- **Framework**: CrewAI
- **Role**: Role-based specialist agents that audit and extract insights from enterprise documents against designated policy frameworks and technical requirements. Pulls context via LlamaIndex tools.
- **Model Used**: Groq Cloud `llama-3.3-70b-versatile`
- **Agents**:
  - *Primary Domain Auditor* (e.g., Legal Auditor)
  - *Secondary Technical Specialist* (e.g., Technical Engineer)
- **Tools**: `query_enterprise_knowledge` (wrapper over Layer 3 Query Engine)

### Layer 5: Adversarial Validation Sandbox
- **Framework**: AutoGen v0.4
- **Role**: Two debate agents stress-test the CrewAI draft report through a structured adversarial loop before delivering the final, polished enterprise artifact.
- **Model Used**: Groq Cloud `llama-3.3-70b-versatile` (via OpenAI-compatible endpoint)
- **Agents**:
  - *Strict_Evaluator* (Critical Reviewer)
  - *Policy_Defender* (Domain Defender)

---

## 🧠 List of Models Used

| Model | Provider / Endpoint | Implemented Layer(s) | Role & Purpose |
| :--- | :--- | :--- | :--- |
| **`llama-3.1-8b-instant`** | Groq Cloud | Layer 1 (Gateway)<br>Layer 2 (Router) | Fast intent classification, strict guardrails, and enterprise gateway orchestration. |
| **`llama-3.3-70b-versatile`** | Groq Cloud | Layer 4 (CrewAI)<br>Layer 5 (AutoGen) | Complex legal/technical reasoning, report drafting, adversarial debate, and deep critical evaluation. |
| **`gemini-embedding-001`** | Google AI Studio | Layer 3 (Data Engine) | Generating highly dimensional semantic representations (3072 dims) of technical and legal documentation. |
| **`LlamaParse Cloud`** | LlamaIndex Cloud | Layer 3 (Data Engine) | Visual/layout-aware parsing of raw PDF documents into structured Markdown format. |

---

## 🔄 System Flow Diagram

![System Architecture](image.png)

```mermaid
graph TD
    %% Styling
    classDef pythonCore fill:#306998,stroke:#FFD43B,stroke-width:2px,color:#fff;
    classDef cloudAPI fill:#e8f4f8,stroke:#2b6cb0,stroke-width:2px,color:#1a365d;
    classDef database fill:#f0fff4,stroke:#2f855a,stroke-width:2px,color:#1c4532;

    %% Flow
    User([User / Enterprise App]) -->|REST API / SSE| FastAPI
    FastAPI[API & State Management]:::pythonCore --> SK

    subgraph "Python Orchestration Core"
        SK[1. Semantic Kernel\nGateway/Memory]:::pythonCore --> Router
        
        Router{2. LangChain Router\nState Machine}:::pythonCore
        
        Router -->|Route: Context Need| LlamaIndex[3. LlamaIndex\nData Engine]:::pythonCore
        Router -->|Route: Execution| Crew[4. CrewAI\nTask Delegation]:::pythonCore
        
        LlamaIndex -.->|Context Provided via Tool| Crew
        
        Crew -->|Draft Report| AutoGen[5. AutoGen v0.4\nAdversarial Sandbox]:::pythonCore
    end

    %% Cloud APIs
    subgraph "Free-Tier Cloud APIs & Storage"
        Router -.->|Inference| Groq1[Groq: llama-3.1-8b-instant]:::cloudAPI
        
        LlamaIndex -.->|Parsing| Parse[LlamaParse API]:::cloudAPI
        LlamaIndex -.->|Embeddings| Gemini1[Google AI: gemini-embedding]:::cloudAPI
        Gemini1 --> Pinecone[(Pinecone Serverless\nVector Index)]:::database
        
        Crew -.->|Deep Reasoning| Groq2[Groq: llama-3.3-70b-versatile]:::cloudAPI
        
        AutoGen -.->|Debate Engine| Groq3[Groq: llama-3.3-70b-versatile]:::cloudAPI
    end

    AutoGen --> Final([Validated Enterprise Report])
```