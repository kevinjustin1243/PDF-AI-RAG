"""Chunking strategies.

Three strategies are supported, selectable per upload:

| Strategy         | Description                       | Params                       |
|------------------|-----------------------------------|------------------------------|
| ``fixed``        | Split by character count          | ``chunk_size``, ``overlap``  |
| ``sentence``     | Split on sentence boundaries      | ``max_sentences``            |
| ``sliding_window`` | Fixed window sliding w/ overlap | ``window_size``, ``step_size`` |

Every strategy chunks page-by-page (extraction is page-aware) and returns a
flat list of ``{"text": str, "metadata": dict}``. ``char_start`` /
``char_end`` are offsets within the source page's text, so a chunk can be
traced back to its exact location.
"""

import re

from .extractor import Page

STRATEGIES = ("fixed", "sentence", "sliding_window")

# Defaults per CLAUDE.md.
DEFAULT_CHUNK_SIZE = 512
DEFAULT_OVERLAP = 64
DEFAULT_MAX_SENTENCES = 5
DEFAULT_WINDOW_SIZE = 512
DEFAULT_STEP_SIZE = 256

# Naive sentence splitter: terminate on . ! ? followed by whitespace.
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _meta(page: int, start: int, end: int, strategy: str) -> dict:
    return {
        "page": page,
        "char_start": start,
        "char_end": end,
        "strategy": strategy,
    }


def _chunk_fixed(text: str, page: int, chunk_size: int, overlap: int) -> list[dict]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and < chunk_size")

    out: list[dict] = []
    step = chunk_size - overlap
    for start in range(0, len(text), step):
        piece = text[start : start + chunk_size]
        if not piece.strip():
            continue
        out.append({
            "text": piece,
            "metadata": _meta(page, start, start + len(piece), "fixed"),
        })
        if start + chunk_size >= len(text):
            break
    return out


def _chunk_sentence(text: str, page: int, max_sentences: int) -> list[dict]:
    if max_sentences <= 0:
        raise ValueError("max_sentences must be positive")

    out: list[dict] = []
    cursor = 0
    sentences = [s for s in _SENTENCE_RE.split(text) if s.strip()]
    for i in range(0, len(sentences), max_sentences):
        group = sentences[i : i + max_sentences]
        joined = " ".join(group)
        start = text.find(group[0], cursor)
        if start == -1:
            start = cursor
        end = start + len(joined)
        cursor = end
        out.append({
            "text": joined,
            "metadata": _meta(page, start, end, "sentence"),
        })
    return out


def _chunk_sliding_window(
    text: str, page: int, window_size: int, step_size: int
) -> list[dict]:
    if window_size <= 0 or step_size <= 0:
        raise ValueError("window_size and step_size must be positive")

    out: list[dict] = []
    for start in range(0, len(text), step_size):
        piece = text[start : start + window_size]
        if not piece.strip():
            continue
        out.append({
            "text": piece,
            "metadata": _meta(page, start, start + len(piece), "sliding_window"),
        })
        if start + window_size >= len(text):
            break
    return out


def chunk_document(
    pages: list[Page],
    strategy: str,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
    max_sentences: int = DEFAULT_MAX_SENTENCES,
    window_size: int = DEFAULT_WINDOW_SIZE,
    step_size: int = DEFAULT_STEP_SIZE,
) -> list[dict]:
    """Chunk an extracted document into a flat, globally-indexed list.

    Each returned dict is ``{"text", "metadata"}`` with ``chunk_index``
    added to the metadata (0-based across the whole document).
    """
    if strategy not in STRATEGIES:
        raise ValueError(
            f"unknown strategy {strategy!r}; expected one of {STRATEGIES}"
        )

    chunks: list[dict] = []
    for page in pages:
        if not page.text.strip():
            continue
        if strategy == "fixed":
            chunks.extend(_chunk_fixed(page.text, page.number, chunk_size, overlap))
        elif strategy == "sentence":
            chunks.extend(_chunk_sentence(page.text, page.number, max_sentences))
        else:  # sliding_window
            chunks.extend(
                _chunk_sliding_window(page.text, page.number, window_size, step_size)
            )

    for idx, chunk in enumerate(chunks):
        chunk["metadata"]["chunk_index"] = idx
    return chunks
