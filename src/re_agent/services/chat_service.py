from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from re_agent.agents.chat_understanding import ChatUnderstandingAgent
from re_agent.core.config import Settings, get_settings
from re_agent.data.models import StockCandidate
from re_agent.data.providers.quant_symbol_provider import QuantSymbolSearchProvider
from re_agent.llm import LLMClient, LLMMessage, LLMRequest, create_llm_client
from re_agent.services.research_service import ResearchRequest, ResearchService
from re_agent.tools.symbol_search import SymbolCandidateProvider, search_stock_candidates


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


@dataclass(frozen=True)
class ChatRequest:
    message: str
    session_id: str | None = None
    messages: list[ChatMessage] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ResolvedEntity:
    type: str
    symbol: str
    name: str | None = None
    market: str = "CN"
    confidence: float = 1.0
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "symbol": self.symbol,
            "name": self.name,
            "market": self.market,
            "confidence": self.confidence,
            "source": self.source,
        }


@dataclass(frozen=True)
class Clarification:
    reason: str
    question: str
    options: list[StockCandidate] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "reason": self.reason,
            "question": self.question,
            "options": [option.to_dict() for option in self.options],
        }


@dataclass(frozen=True)
class ChatResponse:
    status: str
    answer: str
    intent: str
    session_id: str | None = None
    resolved_entities: list[ResolvedEntity] = field(default_factory=list)
    need_clarification: bool = False
    clarification: Clarification | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    references: list[dict[str, Any]] = field(default_factory=list)
    memory_updates: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "answer": self.answer,
            "intent": self.intent,
            "session_id": self.session_id,
            "resolved_entities": [entity.to_dict() for entity in self.resolved_entities],
            "need_clarification": self.need_clarification,
            "clarification": self.clarification.to_dict() if self.clarification else None,
            "tool_calls": self.tool_calls,
            "references": self.references,
            "memory_updates": self.memory_updates,
        }


@dataclass(frozen=True)
class ChatService:
    llm_client: LLMClient
    understanding_agent: ChatUnderstandingAgent
    symbol_search: SymbolCandidateProvider
    research_service: ResearchService
    default_model: str | None = None

    @classmethod
    def create_default(cls, settings: Settings | None = None) -> "ChatService":
        settings = settings or get_settings()
        llm_client = create_llm_client(settings, allow_fake=True)
        assert llm_client is not None
        return cls(
            llm_client=llm_client,
            understanding_agent=ChatUnderstandingAgent(
                llm_client=llm_client,
                model=settings.llm_model,
            ),
            symbol_search=QuantSymbolSearchProvider(
                base_url=settings.quant_service_base_url,
                search_path=settings.quant_stock_search_path,
                timeout_seconds=settings.quant_service_timeout_seconds,
            ),
            research_service=ResearchService.create_default(settings=settings),
            default_model=settings.llm_model,
        )

    def chat(self, request: ChatRequest) -> ChatResponse:
        message = request.message.strip()
        if not message:
            raise ValueError("message 不能为空")

        understanding = self.understanding_agent.understand(
            message=message,
            recent_messages=[
                {"role": chat_message.role, "content": chat_message.content}
                for chat_message in request.messages
            ],
            context=request.context,
        )
        intent = understanding.intent
        stock_mentions = [mention.text for mention in understanding.stock_mentions]
        if not understanding.needs_research_tools and intent == "chat":
            return self._answer_chat(request=request, intent=intent)

        if understanding.needs_research_tools and not stock_mentions:
            return _needs_clarification(
                session_id=request.session_id,
                intent=intent,
                answer="我还不确定你想研究哪只股票，请补充股票名称或代码。",
                reason="missing_stock",
            )

        market = _request_market(request)
        resolutions: list[ResolvedEntity] = []
        for mention in stock_mentions:
            resolution = self._resolve_stock_mention(
                mention=mention,
                market=market,
                session_id=request.session_id,
                intent=intent,
            )
            if isinstance(resolution, ChatResponse):
                return resolution
            resolutions.append(resolution)

        if intent == "single_stock_research" and resolutions:
            symbol = resolutions[0].symbol
            result = self.research_service.generate_single_symbol_report(
                ResearchRequest(symbol=symbol, market=market, objective=message)
            )
            payload = result.to_dict()
            return ChatResponse(
                status="completed",
                answer=str(payload.get("thesis") or ""),
                intent="single_stock_research",
                session_id=request.session_id,
                resolved_entities=resolutions,
                tool_calls=[
                    {
                        "name": "single_symbol_research",
                        "arguments": {"symbol": symbol, "market": market},
                    }
                ],
                references=[],
                memory_updates=[],
            )

        return self._answer_chat(request=request, intent=intent, resolved_entities=resolutions)

    def _answer_chat(
        self,
        *,
        request: ChatRequest,
        intent: str,
        resolved_entities: list[ResolvedEntity] | None = None,
    ) -> ChatResponse:
        response = self.llm_client.complete(
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content=_CHAT_SYSTEM_PROMPT),
                    *[LLMMessage(role=message.role, content=message.content) for message in request.messages[-8:]],
                    LLMMessage(role="user", content=request.message),
                ],
                model=self.default_model,
                temperature=0.3,
                max_tokens=900,
            )
        )
        return ChatResponse(
            status="completed",
            answer=response.content.strip(),
            intent=intent,
            session_id=request.session_id,
            resolved_entities=resolved_entities or [],
        )

    def _resolve_stock_mention(
        self,
        *,
        mention: str,
        market: str,
        session_id: str | None,
        intent: str,
    ) -> ResolvedEntity | ChatResponse:
        candidates = search_stock_candidates(self.symbol_search, mention, market=market, limit=5)
        if not candidates:
            return _needs_clarification(
                session_id=session_id,
                intent=intent,
                answer=f"我没有找到“{mention}”对应的 A股，请确认股票名称或代码。",
                reason="stock_not_found",
            )
        if len(candidates) > 1:
            question = _ambiguous_stock_question(mention, candidates)
            return ChatResponse(
                status="needs_clarification",
                answer=question,
                intent=intent,
                session_id=session_id,
                need_clarification=True,
                clarification=Clarification(
                    reason="ambiguous_stock",
                    question=question,
                    options=candidates,
                ),
            )
        candidate = candidates[0]
        return ResolvedEntity(
            type="stock",
            symbol=candidate.symbol,
            name=candidate.name,
            market=candidate.market,
            confidence=1.0,
            source=candidate.source or "quant_search",
        )


_CHAT_SYSTEM_PROMPT = """你是一个谨慎的投资研究助手。
当前问题不需要调用研究工具时，可以自然回复。
不要编造价格、财务、新闻或公告事实；如果需要事实数据，应说明需要进一步查询。
使用中文回答。
"""


def _request_market(request: ChatRequest) -> str:
    market = request.context.get("market") if isinstance(request.context, dict) else None
    return str(market or "CN").upper()


def _needs_clarification(*, session_id: str | None, intent: str, answer: str, reason: str) -> ChatResponse:
    return ChatResponse(
        status="needs_clarification",
        answer=answer,
        intent=intent,
        session_id=session_id,
        need_clarification=True,
        clarification=Clarification(reason=reason, question=answer),
    )


def _ambiguous_stock_question(mention: str, candidates: list[StockCandidate]) -> str:
    options = "，".join(
        f"{candidate.name or candidate.symbol} {candidate.symbol}" for candidate in candidates
    )
    return f"你说的“{mention}”可能对应多个股票：{options}。请确认你想看哪一个？"
