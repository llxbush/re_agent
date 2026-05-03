from __future__ import annotations

from dataclasses import dataclass
from os import getenv


@dataclass(frozen=True)
class Settings:
    app_name: str = "Investment Research Agent"
    environment: str = getenv("RE_AGENT_ENV", "local")
    tushare_token: str | None = getenv("TUSHARE_TOKEN")
    quant_mysql_url: str | None = getenv("QUANT_MYSQL_URL")
    sec_user_agent: str = getenv("RE_AGENT_SEC_USER_AGENT", "re-agent research contact@example.com")


def get_settings() -> Settings:
    return Settings()
