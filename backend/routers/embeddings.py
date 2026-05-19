"""Embedding inspection route: fetch the raw vector for a chunk."""

from fastapi import APIRouter, HTTPException

from ..models import EmbeddingOut
from ..services.db import get_connection
from ..services.vectorstore import fetch_embedding

router = APIRouter(tags=["embeddings"])


@router.get("/embeddings/{chunk_id}", response_model=EmbeddingOut)
def get_embedding(chunk_id: int) -> EmbeddingOut:
    conn = get_connection()
    try:
        chunk = conn.execute(
            "SELECT 1 FROM chunks WHERE id = ?", (chunk_id,)
        ).fetchone()
        if chunk is None:
            raise HTTPException(status_code=404, detail="chunk not found")

        vec = fetch_embedding(conn, chunk_id)
    finally:
        conn.close()

    if vec is None:
        raise HTTPException(
            status_code=404, detail="no embedding stored for this chunk"
        )
    return EmbeddingOut(chunk_id=chunk_id, dim=len(vec), embedding=vec)
