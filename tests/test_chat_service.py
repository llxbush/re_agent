from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from re_agent.agents.chat_understanding import ChatUnderstandingAgent
from re_agent.llm import LLMMessage, LLMRequest, LLMResponse
from re_agent.services.chat_service import (
    ChatMessage,
    ChatRequest,
    ChatService,
)
from re_agent.tools.symbol_search import StockCandidate, SymbolCandidateProvider


class SequencedLLMClient:
    provider = "test"

    def __init__(self, responses: list[str]) -> None:
        self.responses = responses
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        content = self.responses.pop(0)
        return LLMResponse(content=content, model=request.model or "test-model", provider=self.provider)


class FakeSymbolSearchProvider(SymbolCandidateProvider):
    def __init__(self, results: dict[str, list[StockCandidate]]) -> None:
        self.results = results
        self.queries: list[str] = []

    def search_stock_candidates(
        self,
        query: str,
        *,
        market: str = "CN",
        limit: int = 5,
    ) -> list[StockCandidate]:
        self.queries.append(query)
        return self.results.get(query, [])[:limit]


@dataclass(frozen=True)
class FakeResearchResult:
    symbol: str
    objective: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "objective": self.objective,
            "rating": "neutral",
            "confidence": 0.7,
            "thesis": f"{self.symbol} 测试研究结论",
            "findings": [],
            "open_questions": [],
        }


class FakeResearchService:
    def __init__(self) -> None:
        self.requests: list[Any] = []

    def generate_single_symbol_report(self, request: Any) -> FakeResearchResult:
        self.requests.append(request)
        return FakeResearchResult(symbol=request.symbol, objective=request.objective)


def test_chat_service_resolves_single_stock_and_runs_research() -> None:
    llm = SequencedLLMClient(
        [
            '{"intent":"single_stock_research","needs_research_tools":true,'
            '"stock_mentions":[{"text":"山西汾酒","role":"primary_target"}]}'
        ]
    )
    symbol_search = FakeSymbolSearchProvider(
        {
            "山西汾酒": [
                StockCandidate(symbol="600809", name="山西汾酒", market="CN", source="test")
            ]
        }
    )
    research_service = FakeResearchService()
    service = ChatService(
        llm_client=llm,
        understanding_agent=ChatUnderstandingAgent(llm_client=llm),
        symbol_search=symbol_search,
        research_service=research_service,
    )

    response = service.chat(
        ChatRequest(
            message="我觉得山西汾酒这只票不太行，你帮我看看？",
            context={"source": "quant", "market": "CN"},
        )
    )

    assert response.status == "completed"
    assert response.intent == "single_stock_research"
    assert response.answer == "600809 测试研究结论"
    assert response.resolved_entities[0].symbol == "600809"
    assert symbol_search.queries == ["山西汾酒"]
    assert research_service.requests[0].symbol == "600809"


def test_chat_service_asks_clarification_for_ambiguous_stock() -> None:
    llm = SequencedLLMClient(
        [
            '{"intent":"single_stock_research","needs_research_tools":true,'
            '"stock_mentions":[{"text":"平安","role":"primary_target"}]}'
        ]
    )
    symbol_search = FakeSymbolSearchProvider(
        {
            "平安": [
                StockCandidate(symbol="000001", name="平安银行", market="CN", source="test"),
                StockCandidate(symbol="601318", name="中国平安", market="CN", source="test"),
            ]
        }
    )
    service = ChatService(
        llm_client=llm,
        understanding_agent=ChatUnderstandingAgent(llm_client=llm),
        symbol_search=symbol_search,
        research_service=FakeResearchService(),
    )

    response = service.chat(ChatRequest(message="平安最近怎么样？"))

    assert response.status == "needs_clarification"
    assert response.need_clarification is True
    assert "平安" in response.answer
    assert response.clarification is not None
    assert response.clarification.reason == "ambiguous_stock"
    assert [option.symbol for option in response.clarification.options] == ["000001", "601318"]


def test_chat_service_handles_casual_chat_without_symbol_search() -> None:
    llm = SequencedLLMClient(
        [
            '{"intent":"chat","needs_research_tools":false,"stock_mentions":[]}',
            "可以，今天先聊投资框架也行。",
        ]
    )
    symbol_search = FakeSymbolSearchProvider({})
    service = ChatService(
        llm_client=llm,
        understanding_agent=ChatUnderstandingAgent(llm_client=llm),
        symbol_search=symbol_search,
        research_service=FakeResearchService(),
    )

    response = service.chat(
        ChatRequest(
            message="今天先随便聊两句",
            messages=[ChatMessage(role="user", content="你好")],
        )
    )

    assert response.status == "completed"
    assert response.intent == "chat"
    assert response.answer == "可以，今天先聊投资框架也行。"
    assert symbol_search.queries == []
