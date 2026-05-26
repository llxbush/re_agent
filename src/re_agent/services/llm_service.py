from __future__ import annotations

from dataclasses import dataclass

from re_agent.core.config import Settings, get_settings
from re_agent.llm import (
    LLMClient,
    LLMMessage,
    LLMRequest,
    LLMResponse,
    create_llm_client,
)


@dataclass(frozen=True)
class LLMService:
    """业务侧统一 LLM 调用入口。"""

    client: LLMClient
    default_model: str | None = None

    @classmethod
    def create_default(cls, settings: Settings | None = None) -> "LLMService":
        settings = settings or get_settings()
        client = create_llm_client(settings, allow_fake=True)
        assert client is not None
        return cls(client=client, default_model=settings.llm_model)

    def complete(
        self,
        messages: list[LLMMessage],
        *,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        """执行一次 LLM 补全。"""
        if not messages:
            raise ValueError("messages 不能为空")
        return self.client.complete(
            LLMRequest(
                messages=messages,
                model=model or self.default_model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        )
