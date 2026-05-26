from __future__ import annotations

from re_agent.core.config import Settings, get_settings
from re_agent.llm.client import FakeLLMClient, LLMClient, OpenAICompatibleLLMClient


def create_llm_client(settings: Settings | None = None, *, allow_fake: bool = True) -> LLMClient | None:
    """根据配置创建统一 LLM 客户端。"""
    settings = settings or get_settings()
    if settings.llm_base_url:
        return OpenAICompatibleLLMClient(
            base_url=settings.llm_base_url,
            chat_completions_path=settings.llm_chat_completions_path,
            model=settings.llm_model,
            provider=settings.llm_provider,
            api_key=settings.llm_api_key,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    if allow_fake:
        return FakeLLMClient(model=settings.llm_model)
    return None
