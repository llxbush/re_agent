from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from re_agent.llm import LLMError, LLMMessage
from re_agent.services import LLMService

router = APIRouter(prefix="/llm", tags=["llm"])


class LLMMessagePayload(BaseModel):
    """LLM API 消息。"""

    role: str = Field(description="消息角色，例如 system、user、assistant")
    content: str = Field(min_length=1, description="消息内容")


class LLMCompleteRequest(BaseModel):
    """LLM 补全请求。"""

    messages: list[LLMMessagePayload] = Field(min_length=1)
    model: str | None = None
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, gt=0)


@lru_cache(maxsize=1)
def get_llm_service() -> LLMService:
    """返回默认 LLM 服务实例。"""
    return LLMService.create_default()


@router.post("/complete")
def complete(
    request: LLMCompleteRequest,
    service: LLMService = Depends(get_llm_service),
) -> dict:
    """执行一次 LLM 补全。"""
    try:
        response = service.complete(
            [
                LLMMessage(role=message.role, content=message.content)
                for message in request.messages
            ],
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return response.to_dict()
