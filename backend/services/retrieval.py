"""Shared semantic retrieval.

Both the /search route and the /answer (RAG) pipeline need the same
cosine-similarity lookup, so it lives here once. Similarity uses
sqlite-vec's ``vec_distance_cosine()`` over the joined chunks/embeddings
rows — brute force, but it composes cleanly with the doc_id/page filters
and the local corpus is small.
"""

from __future__ import annotations

import json

# Retrieval needs the embedding stack (to embed the query). Import-guarded
# so the rest of the app still works if it is absent.
try:
    import sqlite_vec

    from .embedder import embed_query

    RETRIEVAL_AVAILABLE = True
except ImportError:
    RETRIEVAL_AVAILABLE = False

from .db import get_connection


def search_chunks(
    query: str,
    top_k: int,
    doc_id: int | None = None,
    page: int | None = None,
) -> list[dict]:
    """Return the top_k most similar chunks as plain dicts.

    Each dict: chunk_id, doc_id, chunk_index, text, distance, score,
    metadata. Raises RuntimeError if the embedding stack is unavailable.
    """
    if not RETRIEVAL_AVAILABLE:
        raise RuntimeError("embedding stack unavailable; cannot run semantic search")

    qvec = sqlite_vec.serialize_float32(embed_query(query).tolist())

    where = ["e.embedding IS NOT NULL"]
    params: list = []
    if doc_id is not None:
        where.append("c.doc_id = ?")
        params.append(doc_id)
    if page is not None:
        where.append("json_extract(c.metadata, '$.page') = ?")
        params.append(page)
    clause = " AND ".join(where)

    sql = f"""
        SELECT c.id, c.doc_id, c.chunk_index, c.text, c.metadata,
               vec_distance_cosine(e.embedding, ?) AS distance
        FROM chunks c
        JOIN embeddings e ON e.chunk_id = c.id
        WHERE {clause}
        ORDER BY distance ASC
        LIMIT ?
    """

    conn = get_connection()
    try:
        rows = conn.execute(sql, [qvec, *params, top_k]).fetchall()
    finally:
        conn.close()

    return [
        {
            "chunk_id": r["id"],
            "doc_id": r["doc_id"],
            "chunk_index": r["chunk_index"],
            "text": r["text"],
            "distance": float(r["distance"]),
            "score": 1.0 - float(r["distance"]),
            "metadata": json.loads(r["metadata"]) if r["metadata"] else None,
        }
        for r in rows
    ]
