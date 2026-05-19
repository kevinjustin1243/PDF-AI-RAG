"""Chunk inspection routes: paginated list and single-chunk fetch."""

import json

from fastapi import APIRouter, HTTPException, Query

from ..models import ChunkList, ChunkOut
from ..services.db import get_connection

router = APIRouter(tags=["chunks"])


def _row_to_chunk(row) -> ChunkOut:
    meta = json.loads(row["metadata"]) if row["metadata"] else None
    return ChunkOut(
        id=row["id"],
        doc_id=row["doc_id"],
        chunk_index=row["chunk_index"],
        text=row["text"],
        metadata=meta,
    )


@router.get("/chunks", response_model=ChunkList)
def list_chunks(
    doc_id: int | None = Query(None),
    page: int | None = Query(None, description="Filter by source PDF page"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> ChunkList:
    where: list[str] = []
    params: list = []
    if doc_id is not None:
        where.append("doc_id = ?")
        params.append(doc_id)
    if page is not None:
        # metadata is JSON; page is stored under the "page" key.
        where.append("json_extract(metadata, '$.page') = ?")
        params.append(page)
    clause = f"WHERE {' AND '.join(where)}" if where else ""

    conn = get_connection()
    try:
        total = conn.execute(
            f"SELECT COUNT(*) AS n FROM chunks {clause}", params
        ).fetchone()["n"]
        rows = conn.execute(
            f"""SELECT * FROM chunks {clause}
                ORDER BY doc_id, chunk_index
                LIMIT ? OFFSET ?""",
            [*params, limit, offset],
        ).fetchall()
    finally:
        conn.close()

    return ChunkList(
        total=total,
        limit=limit,
        offset=offset,
        chunks=[_row_to_chunk(r) for r in rows],
    )


@router.get("/chunks/{chunk_id}", response_model=ChunkOut)
def get_chunk(chunk_id: int) -> ChunkOut:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM chunks WHERE id = ?", (chunk_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="chunk not found")
    return _row_to_chunk(row)
