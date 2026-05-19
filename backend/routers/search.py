"""Semantic search route. Thin wrapper over services.retrieval."""

from fastapi import APIRouter, HTTPException

from ..models import SearchHit, SearchRequest, SearchResponse
from ..services.retrieval import RETRIEVAL_AVAILABLE, search_chunks

router = APIRouter(tags=["search"])


@router.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    if not RETRIEVAL_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="embedding stack unavailable; cannot run semantic search",
        )

    rows = search_chunks(req.query, req.top_k, req.doc_id, req.page)
    hits = [SearchHit(**r) for r in rows]
    return SearchResponse(query=req.query, top_k=req.top_k, hits=hits)
