"""HuggingFace embedding pipeline.

The sentence-transformer model is loaded once and cached (loading per
request is expensive). For the e5 family, search queries must be prefixed
with ``"query: "`` and indexed passages with ``"passage: "`` — omitting
this materially degrades retrieval quality, so it is enforced here rather
than left to callers.

Vectors are 768-dim float32, normalized (cosine similarity).
"""

from __future__ import annotations

import numpy as np

MODEL_NAME = "intfloat/e5-base-v2"
EMBED_DIM = 768
BATCH_SIZE = 32

_model = None  # lazily-loaded SentenceTransformer singleton


def _is_e5(name: str) -> bool:
    return "e5" in name.lower()


def get_model():
    """Return the cached model, loading it on first use."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _encode(texts: list[str]) -> np.ndarray:
    model = get_model()
    vecs = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    return vecs.astype(np.float32)


def embed_passages(texts: list[str]) -> np.ndarray:
    """Embed chunk texts for indexing (adds the e5 ``passage:`` prefix)."""
    if not texts:
        return np.empty((0, EMBED_DIM), dtype=np.float32)
    if _is_e5(MODEL_NAME):
        texts = [f"passage: {t}" for t in texts]
    return _encode(texts)


def embed_query(text: str) -> np.ndarray:
    """Embed a single search query (adds the e5 ``query:`` prefix)."""
    payload = f"query: {text}" if _is_e5(MODEL_NAME) else text
    return _encode([payload])[0]
