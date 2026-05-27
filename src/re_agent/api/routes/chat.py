from __future__ import annotations

from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from re_agent.services.chat_service import ChatMessage, ChatRequest, ChatService

router = APIRouter(tags=["chat"])


class ChatMessagePayload(BaseModel):
    role: str = Field(description="消息角色，例如 user、assistant、system")
    content: str = Field(min_length=1, description="消息内容")


class ChatRequestPayload(BaseModel):
    session_id: str | None = Field(default=None, description="由调用方维护的会话 ID")
    message: str = Field(min_length=1, description="用户本轮原话")
    messages: list[ChatMessagePayload] = Field(default_factory=list, description="最近消息历史")
    context: dict[str, Any] = Field(default_factory=dict, description="调用方页面或工作台上下文")


@lru_cache(maxsize=1)
def get_chat_service() -> ChatService:
    return ChatService.create_default()


@router.post("/chat")
def chat(
    payload: ChatRequestPayload,
    service: ChatService = Depends(get_chat_service),
) -> dict[str, Any]:
    try:
        response = service.chat(
            ChatRequest(
                session_id=payload.session_id,
                message=payload.message,
                messages=[
                    ChatMessage(role=message.role, content=message.content)
                    for message in payload.messages
                ],
                context=payload.context,
            )
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return response.to_dict()
