# AI RAG Project
 
A local Retrieval-Augmented Generation (RAG) system that ingests PDFs, chunks them, embeds chunks into 768-dimensional vectors using HuggingFace sentence-transformer models, stores everything in SQLite (with vector search via sqlite-vec), and exposes a React UI for upload, inspection, and semantic search.
 
---
 
## Project Architecture
 
```
ai-rag-project/
├── backend/
│   ├── main.py              # FastAPI app entry point
│   ├── routers/
│   │   ├── documents.py     # POST /upload, GET /documents
│   │   ├── chunks.py        # GET /chunks, GET /chunks/{id}
│   │   ├── embeddings.py    # GET /embeddings/{chunk_id}
│   │   └── search.py        # POST /search
│   ├── services/
│   │   ├── extractor.py     # PDF text extraction (PyMuPDF)
│   │   ├── chunker.py       # Chunking strategies
│   │   ├── embedder.py      # HuggingFace embedding pipeline
│   │   └── db.py            # SQLite + sqlite-vec setup
│   ├── models.py            # Pydantic request/response models
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── components/
│   │   │   ├── UploadPanel.jsx       # PDF upload + strategy picker
│   │   │   ├── ChunksTable.jsx       # Raw chunk text + JSON metadata
│   │   │   ├── EmbeddingsView.jsx    # Vector preview per chunk
│   │   │   └── SearchPanel.jsx       # Semantic query + filter results
│   │   └── api.js           # Axios calls to FastAPI backend
│   ├── index.html
│   ├── vite.config.js
│   └── package.json
├── data/
│   └── rag.db               # SQLite database (auto-created)
└── CLAUDE.md
```
 
---
 
## Tech Stack
 
| Layer | Choice | Notes |
|---|---|---|
| Backend framework | FastAPI (Python) | Async, auto-docs at /docs |
| PDF extraction | PyMuPDF (`fitz`) | Fast, accurate, page-aware |
| Chunking | Custom Python service | Three strategies (see below) |
| Embedding model | `intfloat/e5-base-v2` | 768-dim, runs locally via sentence-transformers |
| Alt embedding model | `sentence-transformers/all-mpnet-base-v2` | Also 768-dim, good general purpose |
| LLM (Phase 5) | Pluggable; default `google/flan-t5-base` | Answer generation over retrieved chunks. Backend chosen via `RAG_LLM_BACKEND` (`flan-t5` \| `qwen-gguf` \| `none`). Gemma-2b dropped — too heavy for CPU-only target hardware |
| Vector storage | sqlite-vec (`vec0` virtual table) | Cosine similarity ANN search in SQLite |
| Frontend | React + Vite + Tailwind CSS | Single-page app |
| HTTP client | Axios | For frontend → backend calls |
 
---
 
## SQLite Schema
 
```sql
-- Core document registry
CREATE TABLE documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filename    TEXT NOT NULL,
    uploaded_at TEXT DEFAULT (datetime('now')),
    page_count  INTEGER,
    strategy    TEXT,           -- chunking strategy used
    chunk_size  INTEGER,        -- chars per chunk (if fixed)
    overlap     INTEGER         -- overlap chars (if applicable)
);
 
-- Raw text chunks with metadata
CREATE TABLE chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    text        TEXT NOT NULL,
    metadata    TEXT            -- JSON: {page, char_start, char_end, strategy, ...}
);
 
-- Vector embeddings (sqlite-vec virtual table)
CREATE VIRTUAL TABLE embeddings USING vec0(
    chunk_id INTEGER PRIMARY KEY,
    embedding FLOAT[768]        -- 768-dim vector, cosine similarity
);
```
 
---
 
## Chunking Strategies
 
Implemented in `backend/services/chunker.py`. The strategy is selectable per upload from the UI.
 
| Strategy | Description | Parameters |
|---|---|---|
| `fixed` | Split by character count | `chunk_size` (default 512), `overlap` (default 64) |
| `sentence` | Split on sentence boundaries | `max_sentences` per chunk (default 5) |
| `sliding_window` | Fixed window that slides with overlap | `window_size`, `step_size` |
 
All strategies return a list of `{"text": str, "metadata": dict}` objects.
 
---
 
## API Routes
 
Base URL: `http://localhost:8000`
 
### Documents
| Method | Path | Description |
|---|---|---|
| `POST` | `/upload` | Upload a PDF; multipart/form-data with `file`, `strategy`, `chunk_size`, `overlap` |
| `GET` | `/documents` | List all ingested documents |
| `DELETE` | `/documents/{id}` | Delete document and all its chunks/embeddings |
 
### Chunks
| Method | Path | Description |
|---|---|---|
| `GET` | `/chunks?doc_id=&page=&limit=&offset=` | List chunks with optional filters |
| `GET` | `/chunks/{id}` | Get a single chunk with full metadata |
 
### Embeddings
| Method | Path | Description |
|---|---|---|
| `GET` | `/embeddings/{chunk_id}` | Return the raw 768-dim vector for a chunk |
 
### Search
| Method | Path | Description |
|---|---|---|
| `POST` | `/search` | Semantic search; body: `{query, top_k, doc_id?, page?}` |
 
---
 
## Embedding Pipeline
 
Implemented in `backend/services/embedder.py`.
 
1. Load model once at startup (avoid re-loading per request):
   ```python
   from sentence_transformers import SentenceTransformer
   model = SentenceTransformer("intfloat/e5-base-v2")
   ```
2. For e5 models, prepend `"query: "` to search queries and `"passage: "` to chunks being indexed.
3. Encode chunks in batches (batch size 32) to avoid OOM on large documents.
4. Store result as `float32` array in the `embeddings` vec0 table.
5. Similarity search uses sqlite-vec's `vec_distance_cosine()`.
---
 
## React UI Panels
 
| Panel | Component | Key Features |
|---|---|---|
| Upload | `UploadPanel.jsx` | Drag-and-drop PDF, strategy dropdown, chunk_size/overlap sliders, upload progress |
| Chunks | `ChunksTable.jsx` | Paginated table of chunk text, expandable JSON metadata, filter by doc/page |
| Embeddings | `EmbeddingsView.jsx` | Show first 20 dimensions of vector as a bar chart, full vector downloadable as JSON |
| Search | `SearchPanel.jsx` | Text query input, top-k slider, doc filter, results list with similarity score + chunk text |
 
---
 
## Development Setup
 
```bash
# Backend
cd backend
pip install fastapi uvicorn pymupdf sentence-transformers sqlite-vec pydantic
uvicorn main:app --reload --port 8000
 
# Frontend
cd frontend
npm install
npm run dev        # runs on http://localhost:5173
```
 
CORS is configured in `main.py` to allow `http://localhost:5173`.
 
---
 
## Implementation Phases
 
| Phase | Scope | Status |
|---|---|---|
| 1 | FastAPI backend: upload, extract, chunk, store in SQLite | ✅ Done |
| 2 | Embedding pipeline: sentence-transformers → sqlite-vec storage | ✅ Done |
| 3 | Search API: cosine similarity query via sqlite-vec | ✅ Done |
| 4 | React UI: all four panels wired to backend API | ✅ Done |
| 5 | LLM answer generation over retrieved chunks (pluggable, default Flan-T5; backgrounded + polled) | ✅ Done |
 
---
 
## Key Constraints & Decisions
 
- **All models run locally** — no external API calls for embedding or (optionally) generation.
- **Single SQLite file** (`data/rag.db`) — keeps the project fully portable, no separate DB server.
- **sqlite-vec** is the vector extension of choice — install via `pip install sqlite-vec`, load with `sqlite_vec.load(conn)`.
- **768 dimensions** — both `e5-base-v2` and `all-mpnet-base-v2` produce exactly 768-dim vectors; do not switch to a model with different dimensionality without recreating the `embeddings` table.
- **e5 prompt prefix** — always prepend `"passage: "` to chunk text at index time and `"query: "` to search queries when using the e5 family of models. Omitting this degrades retrieval quality significantly.
