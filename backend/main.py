"""FastAPI application entry point.

Phase 1 wiring: documents (upload/list/delete) and chunks (list/get).
Embeddings and search routers will be added in Phases 2-3.

Run with:  uvicorn backend.main:app --reload --port 8000
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import logging

from .routers import answers, chunks, documents, embeddings, llm, search
from .services.db import init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Warm the embedding model once so the first upload isn't slow. Kept
    # best-effort: a missing model/deps must not prevent the app starting
    # (Phase 1 ingestion still works without embeddings).
    try:
        from .services.embedder import get_model

        get_model()
        logger.info("Embedding model loaded.")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Embedding model not loaded (%s); uploads will skip embedding.", exc)
    yield


app = FastAPI(title="AI RAG", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(chunks.router)
app.include_router(embeddings.router)
app.include_router(search.router)
app.include_router(answers.router)
app.include_router(llm.router)


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok"}
