from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from re_agent.llm import LLMClient, LLMMessage, LLMRequest


@dataclass(frozen=True)
class ResearchSynthesis:
    """研究归纳 Agent 的输出。"""

    content: str
    model: str
    provider: str


@dataclass(frozen=True)
class ResearchSynthesisAgent:
    """用 LLM 把结构化研究结果归纳成自然语言结论。"""

    llm_client: LLMClient
    model: str | None = None
    temperature: float = 0.2
    max_tokens: int = 900

    def synthesize(self, research_payload: dict[str, Any]) -> ResearchSynthesis:
        """根据结构化研究 payload 生成最终归纳。"""
        response = self.llm_client.complete(
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content=_SYSTEM_PROMPT),
                    LLMMessage(role="user", content=_build_user_prompt(research_payload)),
                ],
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        )
        return ResearchSynthesis(
            content=response.content.strip(),
            model=response.model,
            provider=response.provider,
        )


_SYSTEM_PROMPT = """你是一个谨慎的投资研究归纳 Agent。
你的任务是把已给出的结构化研究事实整理成自然语言结论。

规则：
- 只能使用输入 payload 中的信息，不要补充未给出的市场事实、新闻或估值。
- 不要把 open_questions 写成已经确认的结论。
- 明确区分优势、担忧、待验证问题。
- 如果信息不足，直接说明信息不足。
- 使用中文，语气专业、克制，避免给出确定性买卖指令。
"""


def _build_user_prompt(research_payload: dict[str, Any]) -> str:
    payload = json.dumps(research_payload, ensure_ascii=False, indent=2)
    return f"""请根据下面的结构化研究结果，写一段最终研究归纳。

输出要求：
- 第一段给出总体判断，包含 rating 和 confidence 的含义。
- 接着归纳最重要的 2-4 个依据。
- 最后列出仍需验证的问题。
- 不要输出 JSON。

结构化研究结果：
{payload}
"""
