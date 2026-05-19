"""RAG answer generation (Phase 5).

POST /answer retrieves the most relevant chunks and asks a local LLM to
write a grounded prose answer. Generation is slow on CPU, so it runs in a
background thread and the client polls GET /answer/{job_id} — same pattern
as document ingestion.
"""

import threading

from fastapi import APIRouter, HTTPException

from ..models import AnswerAccepted, AnswerJobStatus, AnswerRequest, SearchHit
from ..services.genjobs import store
from ..services.llm import generate_answer, list_config
from ..services.retrieval import RETRIEVAL_AVAILABLE, search_chunks

router = APIRouter(tags=["answers"])


def _run(job_id: str, query: str, top_k: int, doc_id, page) -> None:
    try:
        store.update(job_id, status="retrieving")
        chunks = search_chunks(query, top_k, doc_id, page)
        store.update(job_id, sources=chunks)

        if not chunks:
            store.update(
                job_id,
                status="done",
                answer="I don't know based on the provided documents. "
                "(No relevant chunks were retrieved — is anything ingested?)",
            )
            return

        store.update(job_id, status="generating")
        answer = generate_answer(query, chunks)
        store.update(job_id, status="done", answer=answer)
    except Exception as exc:  # noqa: BLE001 — surface to client as job error
        store.update(job_id, status="error", error=str(exc))


@router.post("/answer", status_code=202, response_model=AnswerAccepted)
def ask(req: AnswerRequest) -> AnswerAccepted:
    if not RETRIEVAL_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="embedding stack unavailable; cannot retrieve context",
        )
    if list_config()["active"] == "none":
        raise HTTPException(
            status_code=503,
            detail="answer generation is disabled (select a model in the Ask panel)",
        )

    job_id = store.create(req.query)
    threading.Thread(
        target=_run,
        args=(job_id, req.query, req.top_k, req.doc_id, req.page),
        daemon=True,
    ).start()
    return AnswerAccepted(job_id=job_id, status="pending")


@router.get("/answer/{job_id}", response_model=AnswerJobStatus)
def answer_status(job_id: str) -> AnswerJobStatus:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="answer job not found")
    return AnswerJobStatus(
        job_id=job.job_id,
        status=job.status,
        query=job.query,
        answer=job.answer,
        sources=[SearchHit(**s) for s in job.sources],
        error=job.error,
    )
