"""Runtime LLM model selection (drives the Ask panel's model toggle)."""

from fastapi import APIRouter, HTTPException

from ..models import LLMConfig, LLMConfigUpdate
from ..services.llm import LLMUnavailable, list_config, set_active

router = APIRouter(tags=["llm"])


@router.get("/llm/config", response_model=LLMConfig)
def get_llm_config() -> LLMConfig:
    return LLMConfig(**list_config())


@router.post("/llm/config", response_model=LLMConfig)
def set_llm_config(update: LLMConfigUpdate) -> LLMConfig:
    try:
        cfg = set_active(update.active)
    except LLMUnavailable as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return LLMConfig(**cfg)
