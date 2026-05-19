"""Pluggable local LLM for RAG answer generation (Phase 5).

The active backend is switchable at runtime (see routers/llm.py and the
Ask panel's model selector). Env vars only set the *initial* selection:

    RAG_LLM_BACKEND = flan-t5 (default) | qwen-gguf | none
    RAG_LLM_MODEL   = HF id for the flan-t5 option (default flan-t5-base)
    RAG_LLM_GGUF    = path to a .gguf file (required for qwen-gguf)

Only one model is held in memory at a time: switching drops the cached
generator so the next answer lazily loads the newly-selected one (the
first answer after a switch is therefore slower). This matters on the
target hardware — loading two ~1 GB models at once would risk OOM.

Generation is CPU-bound and slow, so callers must run generate() inside a
background job (routers/answers.py), never in the request path.
"""

from __future__ import annotations

import gc
import os
import threading

GGUF_PATH = os.getenv("RAG_LLM_GGUF", "")

MAX_CONTEXT_CHARS = 2000
MAX_INPUT_TOKENS = 1536
MAX_NEW_TOKENS = 256

# Selectable options surfaced in the UI. Keep ids stable — the frontend
# and any saved preference reference them.
OPTIONS: list[dict] = [
    {
        "id": "flan-t5-base",
        "label": "Flan-T5 Base (fast, grounded)",
        "backend": "flan-t5",
        "model": "google/flan-t5-base",
        "note": "~0.25B · fastest · concise, low hallucination",
    },
    {
        "id": "flan-t5-large",
        "label": "Flan-T5 Large (better quality, slower)",
        "backend": "flan-t5",
        "model": "google/flan-t5-large",
        "note": "~0.78B · slower on CPU · stronger answers",
    },
    {
        "id": "qwen-gguf",
        "label": "Qwen2.5 GGUF (chat-style)",
        "backend": "qwen-gguf",
        "model": GGUF_PATH or "(set RAG_LLM_GGUF)",
        "note": "quantized · needs llama-cpp-python + a .gguf file",
    },
    {
        "id": "none",
        "label": "Disabled",
        "backend": "none",
        "model": "—",
        "note": "answer generation off",
    },
]
_OPTIONS_BY_ID = {o["id"]: o for o in OPTIONS}


def _initial_id() -> str:
    env_backend = os.getenv("RAG_LLM_BACKEND", "flan-t5").lower()
    env_model = os.getenv("RAG_LLM_MODEL", "google/flan-t5-base")
    for o in OPTIONS:
        if o["backend"] == env_backend and (
            env_backend != "flan-t5" or o["model"] == env_model
        ):
            return o["id"]
    return "flan-t5-base"


_lock = threading.Lock()
_active_id = _initial_id()
_generator = None
_generator_id: str | None = None


class LLMUnavailable(RuntimeError):
    """Raised when generation is disabled or a backend's deps are missing."""


def _build_prompt(query: str, chunks: list[dict]) -> str:
    context, used = [], 0
    for i, c in enumerate(chunks, 1):
        piece = f"[{i}] {c['text'].strip()}"
        if used + len(piece) > MAX_CONTEXT_CHARS:
            break
        context.append(piece)
        used += len(piece)
    joined = "\n\n".join(context)
    # Question/instructions before context: the tokenizer truncates from
    # the end, so a clipped long context never drops the question.
    return (
        "Answer the question using only the context. If the answer is not "
        "in the context, reply exactly: \"I don't know based on the "
        "provided documents.\" Cite the bracketed source numbers used.\n\n"
        f"Question: {query}\n\n"
        f"Context:\n{joined}\n\n"
        "Answer:"
    )


class _FlanT5:
    """transformers seq2seq backend — small, CPU-friendly, low-hallucination."""

    def __init__(self, model_name: str) -> None:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
        self.model.eval()

    def generate(self, prompt: str) -> str:
        import torch

        inputs = self.tok(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=MAX_INPUT_TOKENS,
        )
        with torch.no_grad():
            out = self.model.generate(
                **inputs,
                max_new_tokens=MAX_NEW_TOKENS,
                num_beams=2,
                no_repeat_ngram_size=3,
            )
        return self.tok.decode(out[0], skip_special_tokens=True).strip()


class _QwenGGUF:
    """llama.cpp backend for quantized GGUF chat models (optional)."""

    def __init__(self) -> None:
        if not GGUF_PATH or not os.path.exists(GGUF_PATH):
            raise LLMUnavailable(
                "RAG_LLM_GGUF must point to a valid .gguf file for qwen-gguf"
            )
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise LLMUnavailable(
                "llama-cpp-python not installed; `pip install llama-cpp-python`"
            ) from exc
        self.llm = Llama(model_path=GGUF_PATH, n_ctx=2048, verbose=False)

    def generate(self, prompt: str) -> str:
        out = self.llm.create_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=MAX_NEW_TOKENS,
            temperature=0.2,
        )
        return out["choices"][0]["message"]["content"].strip()


def _availability(option: dict) -> tuple[bool, str]:
    """Cheap check (no model load) of whether an option can run."""
    backend = option["backend"]
    if backend in ("flan-t5", "none"):
        return True, ""
    if backend == "qwen-gguf":
        try:
            import llama_cpp  # noqa: F401
        except ImportError:
            return False, "llama-cpp-python not installed"
        if not GGUF_PATH or not os.path.exists(GGUF_PATH):
            return False, "RAG_LLM_GGUF not set to a valid .gguf file"
        return True, ""
    return False, "unknown backend"


def list_config() -> dict:
    """Active selection + all options with availability, for the UI."""
    with _lock:
        active = _active_id
    opts = []
    for o in OPTIONS:
        ok, reason = _availability(o)
        opts.append({**o, "available": ok, "unavailable_reason": reason})
    return {"active": active, "options": opts}


def set_active(option_id: str) -> dict:
    """Switch the active model. Drops the cached generator so the next
    answer loads the new one. Returns the updated config."""
    global _active_id, _generator, _generator_id
    if option_id not in _OPTIONS_BY_ID:
        raise LLMUnavailable(f"unknown model option {option_id!r}")
    with _lock:
        _active_id = option_id
        # Free the previously loaded model before the next one loads.
        _generator = None
        _generator_id = None
        gc.collect()
    return list_config()


def _get_generator():
    """Return a generator for the active option, (re)loading if needed."""
    global _generator, _generator_id
    with _lock:
        active = _active_id
        if _generator is not None and _generator_id == active:
            return _generator
        option = _OPTIONS_BY_ID[active]
        if option["backend"] == "none":
            raise LLMUnavailable("answer generation is disabled")
        # Drop any stale model first to keep peak memory to one model.
        _generator = None
        _generator_id = None
        gc.collect()
        try:
            if option["backend"] == "flan-t5":
                gen = _FlanT5(option["model"])
            elif option["backend"] == "qwen-gguf":
                gen = _QwenGGUF()
            else:
                raise LLMUnavailable(f"unknown backend {option['backend']!r}")
        except LLMUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 — clean 503 for missing deps
            raise LLMUnavailable(
                f"failed to load {option['id']}: {exc}"
            ) from exc
        _generator = gen
        _generator_id = active
        return gen


def generate_answer(query: str, chunks: list[dict]) -> str:
    """Blocking. Build a grounded prompt and return the model's prose.

    The model (re)loads under a lock, but the slow generate() call runs
    outside it so switching/config reads stay responsive.
    """
    gen = _get_generator()
    return gen.generate(_build_prompt(query, chunks))
