from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "Investment Research Agent"
    environment: str = Field(default="local", validation_alias="RE_AGENT_ENV")
    tushare_token: str | None = Field(default=None, validation_alias="TUSHARE_TOKEN")
    quant_mysql_url: str | None = Field(default=None, validation_alias="QUANT_MYSQL_URL")
    sec_user_agent: str = Field(
        default="re-agent research contact@example.com",
        validation_alias="RE_AGENT_SEC_USER_AGENT",
    )
    llm_provider: str = Field(
        default="openai-compatible",
        validation_alias="RE_AGENT_LLM_PROVIDER",
    )
    llm_base_url: str | None = Field(
        default=None,
        validation_alias="RE_AGENT_LLM_BASE_URL",
    )
    llm_chat_completions_path: str = Field(
        default="/chat/completions",
        validation_alias="RE_AGENT_LLM_CHAT_COMPLETIONS_PATH",
    )
    llm_api_key: str | None = Field(
        default=None,
        validation_alias="RE_AGENT_LLM_API_KEY",
    )
    llm_model: str = Field(
        default="local-default",
        validation_alias="RE_AGENT_LLM_MODEL",
    )
    llm_timeout_seconds: float = Field(
        default=60.0,
        validation_alias="RE_AGENT_LLM_TIMEOUT_SECONDS",
    )
    quant_service_base_url: str = Field(
        default="http://127.0.0.1:8000",
        validation_alias="RE_AGENT_QUANT_BASE_URL",
    )
    quant_stock_search_path: str = Field(
        default="/api/stocks/search",
        validation_alias="RE_AGENT_QUANT_STOCK_SEARCH_PATH",
    )
    quant_service_timeout_seconds: float = Field(
        default=10.0,
        validation_alias="RE_AGENT_QUANT_TIMEOUT_SECONDS",
    )


def get_settings() -> Settings:
    return Settings()
