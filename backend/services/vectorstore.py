"""Helpers for reading/writing vectors in the sqlite-vec ``embeddings`` table.

Vectors are stored as serialized float32 blobs in the ``vec0`` virtual
table. These helpers centralize the (de)serialization so routers and the
embedding pipeline never touch the wire format directly.
"""

from __future__ import annotations

import sqlite3

import numpy as np

from .embedder import EMBED_DIM


def store_embeddings(
    conn: sqlite3.Connection,
    chunk_ids: list[int],
    vectors: np.ndarray,
) -> int:
    """Insert (chunk_id, vector) rows into the embeddings table.

    Existing rows for the same chunk_id are replaced so re-embedding a
    chunk is idempotent. Returns the number of vectors stored.
    """
    import sqlite_vec

    if len(chunk_ids) != len(vectors):
        raise ValueError("chunk_ids and vectors length mismatch")

    rows = [
        (cid, sqlite_vec.serialize_float32(vec.astype(np.float32).tolist()))
        for cid, vec in zip(chunk_ids, vectors)
    ]
    # vec0 has no UPSERT; delete-then-insert keeps re-embedding idempotent.
    conn.executemany(
        "DELETE FROM embeddings WHERE chunk_id = ?",
        [(cid,) for cid in chunk_ids],
    )
    conn.executemany(
        "INSERT INTO embeddings (chunk_id, embedding) VALUES (?, ?)", rows
    )
    return len(rows)


def fetch_embedding(
    conn: sqlite3.Connection, chunk_id: int
) -> list[float] | None:
    """Return the raw 768-dim vector for a chunk, or None if absent."""
    row = conn.execute(
        "SELECT embedding FROM embeddings WHERE chunk_id = ?", (chunk_id,)
    ).fetchone()
    if row is None:
        return None
    blob = row["embedding"]
    vec = np.frombuffer(blob, dtype=np.float32)
    if vec.shape[0] != EMBED_DIM:
        raise ValueError(
            f"stored vector has {vec.shape[0]} dims, expected {EMBED_DIM}"
        )
    return vec.tolist()
