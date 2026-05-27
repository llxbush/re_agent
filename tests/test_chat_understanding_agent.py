from __future__ import annotations

from re_agent.agents.chat_understanding import ChatUnderstandingAgent
from re_agent.llm import LLMRequest, LLMResponse


class SequencedLLMClient:
    provider = "test"

    def __init__(self, responses: list[str]) -> None:
        self.responses = responses
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(
            content=self.responses.pop(0),
            model=request.model or "test-model",
            provider=self.provider,
        )


def test_chat_understanding_agent_extracts_intent_and_stock_mentions() -> None:
    llm = SequencedLLMClient(
        [
            '{"intent":"single_symbol_research","needs_research_tools":true,'
            '"stock_mentions":[{"text":"山西汾酒","role":"primary_target"}]}'
        ]
    )
    agent = ChatUnderstandingAgent(llm_client=llm, model="deepseek-test")

    understanding = agent.understand(
        message="帮我看看山西汾酒",
        recent_messages=[{"role": "user", "content": "你好"}],
        context={"market": "CN"},
    )

    assert understanding.intent == "single_stock_research"
    assert understanding.needs_research_tools is True
    assert [mention.text for mention in understanding.stock_mentions] == ["山西汾酒"]
    assert understanding.stock_mentions[0].role == "primary_target"
    assert llm.requests[0].model == "deepseek-test"


def test_chat_understanding_agent_falls_back_to_chat_for_invalid_json() -> None:
    agent = ChatUnderstandingAgent(llm_client=SequencedLLMClient(["不是 JSON"]))

    understanding = agent.understand(message="今天先聊两句")

    assert understanding.intent == "chat"
    assert understanding.needs_research_tools is False
    assert understanding.stock_mentions == []
