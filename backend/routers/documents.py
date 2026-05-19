"""Document ingestion routes: upload, list, delete.

``POST /upload`` runs the Phase 1 pipeline end-to-end: extract pages with
PyMuPDF, chunk with the chosen strategy, and persist the document plus its
chunks in SQLite. Embedding (Phase 2) is intentionally out of scope here.
"""

import json
import threading

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..models import DeleteResponse, DocumentOut, JobStatus, UploadAccepted
from ..services import chunker
from ..services.db import get_connection
from ..services.extractor import extract_pages
from ..services.jobs import store

# Embedding (Phase 2) is best-effort: if the embedding stack is not
# installed, upload still ingests and chunks the document.
try:
    from ..services.embedder import embed_passages
    from ..services.vectorstore import store_embeddings

    _EMBEDDING_AVAILABLE = True
except ImportError:
    _EMBEDDING_AVAILABLE = False

router = APIRouter(tags=["documents"])


# Chunks per embed/store/commit cycle. Drives how often progress updates
# and how much work is lost if the process dies mid-ingest.
EMBED_BATCH = 64


def _ingest(job_id: str, pdf_bytes: bytes, filename: str, strategy: str, params: dict) -> None:
    """Background ingestion: extract → chunk → store → embed in batches.

    Runs in its own thread with its own SQLite connection (a connection
    may only be used by the thread that opened it). Progress is written to
    the shared job store after each embed batch so the UI can poll it.
    """
    try:
        store.update(job_id, status="extracting")
        pages = extract_pages(pdf_bytes)

        store.update(job_id, status="chunking")
        chunks = chunker.chunk_document(pages, strategy, **params)

        store.update(job_id, status="storing", total_chunks=len(chunks))
        conn = get_connection()
        try:
            cur = conn.execute(
                """INSERT INTO documents (filename, page_count, strategy, chunk_size, overlap)
                   VALUES (?, ?, ?, ?, ?)""",
                (filename, len(pages), strategy,
                 params["chunk_size"], params["overlap"]),
            )
            doc_id = cur.lastrowid
            conn.executemany(
                """INSERT INTO chunks (doc_id, chunk_index, text, metadata)
                   VALUES (?, ?, ?, ?)""",
                [
                    (doc_id, c["metadata"]["chunk_index"], c["text"],
                     json.dumps(c["metadata"]))
                    for c in chunks
                ],
            )
            conn.commit()
            store.update(job_id, doc_id=doc_id)

            if _EMBEDDING_AVAILABLE and chunks:
                store.update(job_id, status="embedding")
                rows = conn.execute(
                    "SELECT id, text FROM chunks WHERE doc_id = ? ORDER BY chunk_index",
                    (doc_id,),
                ).fetchall()
                for i in range(0, len(rows), EMBED_BATCH):
                    batch = rows[i : i + EMBED_BATCH]
                    vectors = embed_passages([r["text"] for r in batch])
                    store_embeddings(conn, [r["id"] for r in batch], vectors)
                    conn.commit()
                    store.incr_embedded(job_id, len(batch))

            store.update(job_id, status="done")
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001 — any failure must reach the client
        store.update(job_id, status="error", error=str(exc))


@router.post("/upload", status_code=202, response_model=UploadAccepted)
async def upload_document(
    file: UploadFile = File(...),
    strategy: str = Form("fixed"),
    chunk_size: int = Form(chunker.DEFAULT_CHUNK_SIZE),
    overlap: int = Form(chunker.DEFAULT_OVERLAP),
    max_sentences: int = Form(chunker.DEFAULT_MAX_SENTENCES),
    window_size: int = Form(chunker.DEFAULT_WINDOW_SIZE),
    step_size: int = Form(chunker.DEFAULT_STEP_SIZE),
) -> UploadAccepted:
    # Validate synchronously so bad requests get an immediate 422; the
    # heavy pipeline is then handed off to a background thread and the
    # client polls GET /jobs/{id}.
    if strategy not in chunker.STRATEGIES:
        raise HTTPException(
            status_code=422,
            detail=f"unknown strategy {strategy!r}; expected one of {chunker.STRATEGIES}",
        )

    filename = file.filename or "upload.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=422, detail="only PDF files are supported")

    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=422, detail="uploaded file is empty")

    params = {
        "chunk_size": chunk_size,
        "overlap": overlap,
        "max_sentences": max_sentences,
        "window_size": window_size,
        "step_size": step_size,
    }
    job_id = store.create(filename)
    threading.Thread(
        target=_ingest,
        args=(job_id, pdf_bytes, filename, strategy, params),
        daemon=True,
    ).start()
    return UploadAccepted(job_id=job_id, status="pending")


@router.get("/jobs/{job_id}", response_model=JobStatus)
def job_status(job_id: str) -> JobStatus:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return JobStatus(
        job_id=job.job_id,
        status=job.status,
        filename=job.filename,
        doc_id=job.doc_id,
        total_chunks=job.total_chunks,
        embedded_chunks=job.embedded_chunks,
        error=job.error,
    )


@router.get("/documents", response_model=list[DocumentOut])
def list_documents() -> list[DocumentOut]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM documents ORDER BY id DESC"
        ).fetchall()
    finally:
        conn.close()
    return [DocumentOut(**dict(r)) for r in rows]


@router.delete("/documents/{doc_id}", response_model=DeleteResponse)
def delete_document(doc_id: int) -> DeleteResponse:
    conn = get_connection()
    try:
        exists = conn.execute(
            "SELECT 1 FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        if exists is None:
            raise HTTPException(status_code=404, detail="document not found")

        # Clean up embeddings if the vec0 table is present (no ON DELETE
        # CASCADE reaches a virtual table).
        chunk_ids = [
            r["id"]
            for r in conn.execute(
                "SELECT id FROM chunks WHERE doc_id = ?", (doc_id,)
            ).fetchall()
        ]
        try:
            conn.executemany(
                "DELETE FROM embeddings WHERE chunk_id = ?",
                [(cid,) for cid in chunk_ids],
            )
        except Exception:
            pass  # embeddings table not created yet (Phase 1)

        conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        conn.commit()
    finally:
        conn.close()
    return DeleteResponse(deleted=True, document_id=doc_id)
