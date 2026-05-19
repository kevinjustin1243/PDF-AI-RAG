"""Pydantic request/response models."""

from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    id: int
    filename: str
    uploaded_at: str | None = None
    page_count: int | None = None
    strategy: str | None = None
    chunk_size: int | None = None
    overlap: int | None = None


class UploadAccepted(BaseModel):
    """Returned immediately (202) — ingestion continues in the background."""

    job_id: str
    status: str


class JobStatus(BaseModel):
    job_id: str
    status: str
    filename: str
    doc_id: int | None = None
    total_chunks: int = 0
    embedded_chunks: int = 0
    error: str | None = None


class EmbeddingOut(BaseModel):
    chunk_id: int
    dim: int
    embedding: list[float]


class ChunkOut(BaseModel):
    id: int
    doc_id: int
    chunk_index: int
    text: str
    metadata: dict | None = None


class ChunkList(BaseModel):
    total: int
    limit: int
    offset: int
    chunks: list[ChunkOut]


class DeleteResponse(BaseModel):
    deleted: bool
    document_id: int


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(5, ge=1, le=100)
    doc_id: int | None = None
    page: int | None = None


class SearchHit(BaseModel):
    chunk_id: int
    doc_id: int
    chunk_index: int
    text: str
    score: float  # cosine similarity in [-1, 1]; higher is more similar
    distance: float  # cosine distance returned by sqlite-vec
    metadata: dict | None = None


class SearchResponse(BaseModel):
    query: str
    top_k: int
    hits: list[SearchHit]


class AnswerRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(5, ge=1, le=20)
    doc_id: int | None = None
    page: int | None = None


class AnswerAccepted(BaseModel):
    """Returned immediately (202) — generation continues in the background."""

    job_id: str
    status: str


class AnswerJobStatus(BaseModel):
    job_id: str
    status: str  # pending|retrieving|generating|done|error
    query: str
    answer: str | None = None
    sources: list[SearchHit] = []
    error: str | None = None


class LLMOption(BaseModel):
    id: str
    label: str
    backend: str
    model: str
    note: str
    available: bool
    unavailable_reason: str = ""


class LLMConfig(BaseModel):
    active: str
    options: list[LLMOption]


class LLMConfigUpdate(BaseModel):
    active: str
