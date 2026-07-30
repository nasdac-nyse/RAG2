# Feature Intelligence Agent

Evidence-Based Product Intelligence System for generating feature comparison battle cards from vendor documentation.

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│   React UI  │────▶│  FastAPI     │────▶│  ChromaDB       │
│  (Frontend) │     │  (Backend)   │     │  (Vector Store) │
└─────────────┘     └──────┬───────┘     └─────────────────┘
                           │
                    ┌──────▼───────┐
                    │  3-Agent     │
                    │  Pipeline    │
                    ├──────────────┤
                    │ Agent 1: Extract   │
                    │ Agent 2: Normalize │
                    │ Agent 3: Compare   │
                    └──────────────┘
```

## Key Principles

- **Evidence-First**: Every feature must have a supporting quote from uploaded documentation
- **No Hallucinations**: AI never uses model knowledge, only retrieved document chunks
- **Strict Presence**: Features are either ✔ Supported or ✖ Not Found — never "probably" or "likely"
- **Traceable**: Every comparison cell links back to source document, page, and quote

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React, TypeScript, TailwindCSS, shadcn/ui |
| Backend | FastAPI (Python), async SQLAlchemy |
| Vector Store | ChromaDB with sentence-transformers embeddings |
| LLM | OpenAI, Groq, Mistral, OpenRouter, Gemini, Anthropic (configurable) |
| Documents | PDF, DOCX, PPTX, TXT, Markdown, HTML, URLs, pasted text |

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- An API key for your chosen LLM provider

### Backend Setup

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API key and provider settings

uvicorn app.main:app --reload --port 8000
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

### Docker (Optional)

```bash
docker-compose up --build
```

## Configuration

Edit `backend/.env`:

```env
LLM_PROVIDER=openai          # openai | groq | mistral | openrouter | gemini | anthropic
LLM_MODEL=gpt-4o-mini
OPENAI_API_KEY=sk-...
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
CHUNK_SIZE=1000
TOP_K_RETRIEVAL=10
```

## Usage Workflow

1. **Create Project** — Name your comparison project
2. **Add Vendors** — Add 2+ vendors (e.g., CrowdStrike, SentinelOne)
3. **Upload Documents** — Upload PDFs, DOCX, URLs, or paste text for each vendor
4. **Run Analysis** — Executes the 3-agent pipeline:
   - Agent 1 extracts features with evidence
   - Agent 2 normalizes equivalent feature names
   - Agent 3 generates the comparison matrix
5. **Review Results** — Browse comparison table, evidence, and statistics
6. **Export** — Download as CSV, Excel, Markdown, or PDF

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| GET/POST | `/api/projects` | List/create projects |
| POST | `/api/projects/{id}/vendors` | Add vendor |
| POST | `/api/projects/{id}/vendors/{vid}/documents/upload` | Upload file |
| POST | `/api/projects/{id}/vendors/{vid}/documents/paste` | Paste text |
| POST | `/api/projects/{id}/vendors/{vid}/documents/url` | Add URL |
| POST | `/api/projects/{id}/analysis/run` | Start analysis |
| GET | `/api/projects/{id}/analysis/results` | Get latest results |
| GET | `/api/projects/{id}/export/{format}` | Export battle card |

## Project Structure

```
RAG2/
├── backend/
│   ├── app/
│   │   ├── api/routes/          # FastAPI route handlers
│   │   ├── core/                # Database, config, dependencies
│   │   ├── models/              # SQLAlchemy + Pydantic models
│   │   └── services/
│   │       ├── agents/          # 3 AI agents + prompts
│   │       ├── llm/             # Multi-provider LLM abstraction
│   │       ├── document_processor.py
│   │       ├── vector_store.py
│   │       ├── rag.py
│   │       ├── pipeline.py
│   │       └── export_service.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── src/
│       ├── components/          # UI components
│       ├── pages/               # Page views
│       ├── services/            # API client
│       └── types/               # TypeScript types
└── docker-compose.yml
```

## License

MIT
