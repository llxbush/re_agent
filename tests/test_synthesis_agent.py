from __future__ import annotations

from datetime import date

from re_agent.agents.fundamental import FundamentalAgent
from re_agent.agents.synthesis import ResearchSynthesisAgent
from re_agent.data.models import FinancialMetric, Market, StatementType
from re_agent.llm import LLMRequest, LLMResponse
from re_agent.workflows import (
    AgentResearchSynthesizer,
    ResearchOrchestrator,
    RuleBasedResearchExecutor,
)


class CaptureLLMClient:
    provider = "capture"

    def __init__(self, content: str = "LLM 归纳完成。") -> None:
        self.content = content
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(
            content=self.content,
            model=request.model or "capture-model",
            provider=self.provider,
        )


class SynthesisWorkflowProvider:
    def get_statement_metrics(self, symbol: str, statement_type: StatementType) -> list[FinancialMetric]:
        assert symbol == "600519"
        if statement_type is StatementType.INCOME:
            return [
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 100.0, date(2023, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 50.0, date(2023, 12, 31)),
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 120.0, date(2024, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 60.0, date(2024, 12, 31)),
            ]
        if statement_type is StatementType.BALANCE_SHEET:
            return [
                _metric(statement_type, "TOTAL_ASSETS", 200.0, date(2024, 12, 31)),
                _metric(statement_type, "TOTAL_LIABILITIES", 40.0, date(2024, 12, 31)),
            ]
        if statement_type is StatementType.CASH_FLOW:
            return [_metric(statement_type, "NETCASH_OPERATE", 70.0, date(2024, 12, 31))]
        return []


def test_research_synthesis_agent_calls_llm_with_structured_payload() -> None:
    llm_client = CaptureLLMClient()
    agent = ResearchSynthesisAgent(llm_client=llm_client, model="synthesis-model")

    synthesis = agent.synthesize(
        {
            "symbol": "600519",
            "rating": "constructive",
            "confidence": 0.7,
            "findings": [{"title": "收入增长", "detail": "同比增长"}],
            "open_questions": ["需要验证现金流持续性"],
        }
    )

    assert synthesis.content == "LLM 归纳完成。"
    assert synthesis.model == "synthesis-model"
    assert synthesis.provider == "capture"
    assert len(llm_client.requests) == 1
    request = llm_client.requests[0]
    assert request.messages[0].role == "system"
    assert "谨慎的投资研究归纳 Agent" in request.messages[0].content
    assert "600519" in request.messages[1].content
    assert "需要验证现金流持续性" in request.messages[1].content


def test_agent_research_synthesizer_replaces_thesis_without_changing_facts() -> None:
    llm_client = CaptureLLMClient(content="这是 LLM 最终归纳。")
    fundamental_agent = FundamentalAgent(SynthesisWorkflowProvider(), periods=2)
    orchestrator = ResearchOrchestrator(
        executor=RuleBasedResearchExecutor(fundamental_agent),
        synthesizer=AgentResearchSynthesizer(
            synthesis_agent=ResearchSynthesisAgent(llm_client=llm_client)
        ),
    )

    result = orchestrator.run("600519", "判断是否值得进入长期观察池")

    assert result.thesis == "这是 LLM 最终归纳。"
    assert result.rating in {"constructive", "positive"}
    assert result.findings
    assert result.open_questions
    assert result.synthesis == {
        "mode": "llm",
        "provider": "capture",
        "model": "capture-model",
        "fallback_mode": "rule_based",
    }
    assert len(llm_client.requests) == 1


def _metric(
    statement_type: StatementType,
    metric: str,
    value: float,
    period_end: date,
) -> FinancialMetric:
    return FinancialMetric(
        symbol="600519",
        market=Market.CN,
        statement_type=statement_type,
        metric=metric,
        value=value,
        unit="CNY",
        period_end=period_end,
        fiscal_year=period_end.year,
        fiscal_period="年报",
        filed_at=date(period_end.year + 1, 4, 1),
        source="fake",
    )
