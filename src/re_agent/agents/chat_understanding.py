from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from re_agent.llm import LLMClient, LLMMessage, LLMRequest

SINGLE_STOCK_RESEARCH_INTENTS = {
    "single_stock_research",
    "single_symbol_research",
    "stock_research",
}


@dataclass(frozen=True)
class StockMention:
    text: str
    role: str = "primary_target"


@dataclass(frozen=True)
class ChatUnderstanding:
    intent: str = "chat"
    needs_research_tools: bool = False
    stock_mentions: list[StockMention] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChatUnderstandingAgent:
    """判断通用 chat 请求应进入哪个能力域。"""

    llm_client: LLMClient
    model: str | None = None
    temperature: float = 0.0
    max_tokens: int = 600

    def understand(
        self,
        *,
        message: str,
        recent_messages: list[dict[str, str]] | None = None,
        context: dict[str, Any] | None = None,
    ) -> ChatUnderstanding:
        response = self.llm_client.complete(
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content=_SYSTEM_PROMPT),
                    LLMMessage(
                        role="user",
                        content=_build_user_prompt(
                            message=message,
                            recent_messages=recent_messages or [],
                            context=context or {},
                        ),
                    ),
                ],
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        )
        return _understanding_from_payload(_parse_json_object(response.content))


_SYSTEM_PROMPT = """你是 re_agent 的对话理解 Agent。
只输出 JSON，不要输出解释。
任务：
- 判断用户是在闲聊，还是要做股票研究、行情分析、财报分析、新闻公告分析。
- 如果用户提到股票、公司简称、股票代码，只抽取原文片段，不要编造股票代码。
- 股票代码最终必须由数据库搜索确认。

JSON 字段：
{
  "intent": "chat | single_stock_research | market_data | financial_analysis | news_research",
  "needs_research_tools": true,
  "stock_mentions": [{"text": "<用户原文中的股票名称或代码片段>", "role": "primary_target"}]
}

规则：
- `stock_mentions[].text` 必须来自用户原文或最近上下文，不要照抄占位符。
- 如果用户没有提到股票、公司简称或股票代码，`stock_mentions` 必须是空数组。
"""


def _build_user_prompt(
    *,
    message: str,
    recent_messages: list[dict[str, str]],
    context: dict[str, Any],
) -> str:
    payload = {
        "message": message,
        "recent_messages": recent_messages[-8:],
        "context": context,
    }
    return json.dumps(payload, ensure_ascii=False)


def _parse_json_object(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _understanding_from_payload(payload: dict[str, Any]) -> ChatUnderstanding:
    intent = _normalize_intent(str(payload.get("intent") or "chat"))
    return ChatUnderstanding(
        intent=intent,
        needs_research_tools=bool(payload.get("needs_research_tools")),
        stock_mentions=_stock_mentions(payload),
        raw=payload,
    )


def _normalize_intent(intent: str) -> str:
    if intent in SINGLE_STOCK_RESEARCH_INTENTS:
        return "single_stock_research"
    return intent or "chat"


def _stock_mentions(payload: dict[str, Any]) -> list[StockMention]:
    mentions = payload.get("stock_mentions") or []
    result: list[StockMention] = []
    if not isinstance(mentions, list):
        return result

    for mention in mentions:
        if isinstance(mention, str) and mention.strip():
            result.append(StockMention(text=mention.strip()))
        elif isinstance(mention, dict):
            text = mention.get("text")
            role = mention.get("role")
            if isinstance(text, str) and text.strip():
                result.append(
                    StockMention(
                        text=text.strip(),
                        role=str(role or "primary_target"),
                    )
                )
    return result
