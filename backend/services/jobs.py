"""In-memory ingestion job store.

The app is a single process backed by one SQLite file, so a process-local
dict (guarded by a lock) is the right amount of machinery for tracking
background uploads — no Redis/Celery needed. Jobs do not survive a restart,
which is acceptable: a dropped job just means re-uploading.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import asdict, dataclass, field

# Lifecycle: pending → extracting → chunking → storing → embedding → done
#                                                              ↘ error
VALID_STATUSES = (
    "pending",
    "extracting",
    "chunking",
    "storing",
    "embedding",
    "done",
    "error",
)


@dataclass
class Job:
    job_id: str
    filename: str
    status: str = "pending"
    doc_id: int | None = None
    total_chunks: int = 0
    embedded_chunks: int = 0
    error: str | None = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def as_dict(self) -> dict:
        return asdict(self)


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def create(self, filename: str) -> str:
        job_id = uuid.uuid4().hex
        with self._lock:
            self._jobs[job_id] = Job(job_id=job_id, filename=filename)
        return job_id

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            job = self._jobs.get(job_id)
            # Return a copy so callers never see a torn mid-update state.
            return Job(**job.as_dict()) if job else None

    def update(self, job_id: str, **fields) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            for k, v in fields.items():
                setattr(job, k, v)
            job.updated_at = time.time()

    def incr_embedded(self, job_id: str, n: int) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            job.embedded_chunks += n
            job.updated_at = time.time()


store = JobStore()
