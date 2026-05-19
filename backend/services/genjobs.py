"""In-memory store for RAG answer-generation jobs.

Separate from the ingestion job store (services/jobs.py) because the
payload differs (query/answer/sources vs. chunk counts). Same rationale:
single-process app, a locked dict is enough.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import asdict, dataclass, field

# pending → retrieving → generating → done  (→ error on failure)


@dataclass
class AnswerJob:
    job_id: str
    query: str
    status: str = "pending"
    answer: str | None = None
    sources: list = field(default_factory=list)
    error: str | None = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def as_dict(self) -> dict:
        return asdict(self)


class AnswerJobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, AnswerJob] = {}
        self._lock = threading.Lock()

    def create(self, query: str) -> str:
        job_id = uuid.uuid4().hex
        with self._lock:
            self._jobs[job_id] = AnswerJob(job_id=job_id, query=query)
        return job_id

    def get(self, job_id: str) -> AnswerJob | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return AnswerJob(**job.as_dict()) if job else None

    def update(self, job_id: str, **fields) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            for k, v in fields.items():
                setattr(job, k, v)
            job.updated_at = time.time()


store = AnswerJobStore()
