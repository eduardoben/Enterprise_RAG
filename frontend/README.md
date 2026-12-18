# EnterRAG Frontend (`frontend/`)

React 19 + TypeScript + Vite web interface for the **Enterprise_RAG** 5-layer pipeline.

## Key Features

- **Real-Time SSE Streaming (`src/components/Chat.tsx`):** Connects to `POST /chat/stream`, updating live pipeline status (`status`, `draft`, `final`, `error`) and rendering Markdown safely via `StreamingMarkdownRenderer.tsx` (`react-markdown` + `remark-gfm` + `DOMPurify`).
- **Scenario Switcher & YAML Editor (`src/components/Sidebar.tsx`, `src/components/NewScenarioModal.tsx`):** Switch between backend scenarios (`default_client`, `conversational_rag`, `compliance_auditor`, `contract_negotiator`) or prototype/validate custom YAML scenarios in-browser with `js-yaml`.
  - *Note:* Custom scenarios created in `NewScenarioModal` are currently stored in client-side React state (`customScenarios`) and must also be saved to `configs/<key>.yaml` on the backend to execute via `/chat/stream`.
- **Knowledge Base Management (`Sidebar.tsx`):** Upload `.pdf`, `.txt`, `.md`, `.csv`, `.docx` files (`POST /api/documents/upload`), inspect LlamaCloud/Pinecone ingestion status (`GET /api/documents`), trigger batch ingestion (`POST /api/documents/ingest`), and delete files (`DELETE /api/documents/{filename}`).
- **Ephemeral Compliance Audit Upload (`Chat.tsx`):** When `compliance_auditor` is active, upload a file directly into the chat bar (`POST /api/parse_document`) to extract Markdown without indexing it into permanent vector storage.
- **Bilingual UI & Theme (`src/i18n.ts`, `src/index.css`):** English (`EN`) and Spanish (`ES`) translations via `i18next`, plus dark/light mode toggle.

## Development & Build Commands

```bash
cd frontend
npm install
npm run dev      # Starts Vite dev server on http://localhost:5173 (proxies /api and /chat to :8000)
npm run build    # Type-checks (tsc -b) and builds production bundle
npm run lint     # Runs ESLint
```

## API Proxy & Auth Notes

- `vite.config.ts` proxies `/api/*` and `/chat/*` to `http://127.0.0.1:8000`.
- `Sidebar.tsx` and `Chat.tsx` currently send `'X-API-Key': 'myAPI'`. Match `RAG_API_KEY=myAPI` (or leave `RAG_API_KEY` unset for dev bypass) when running locally.
