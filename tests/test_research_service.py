from __future__ import annotations

from datetime import date

import pytest

from re_agent.agents.fundamental import FundamentalAgent
from re_agent.data.models import FinancialMetric, Market, StatementType
from re_agent.services import ResearchRequest, ResearchService
from re_agent.workflows import ResearchOrchestrator, RuleBasedResearchExecutor, SingleSymbolResearchWorkflow


class ServiceTestProvider:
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


def test_research_service_runs_single_symbol_workflow() -> None:
    service = _service()

    result = service.generate_single_symbol_report(
        ResearchRequest(
            symbol=" 600519 ",
            objective="判断是否值得进入长期观察池",
        )
    )

    assert result.symbol == "600519"
    assert result.objective == "判断是否值得进入长期观察池"
    assert result.rating in {"constructive", "positive"}
    assert result.plan.tasks[0].kind.value == "fundamental"


def test_research_service_rejects_empty_symbol_and_unsupported_market() -> None:
    service = _service()

    with pytest.raises(ValueError, match="symbol 不能为空"):
        service.generate_single_symbol_report(ResearchRequest(symbol=" "))

    with pytest.raises(ValueError, match="仅支持 A股市场 CN"):
        service.generate_single_symbol_report(ResearchRequest(symbol="600519", market="US"))


def _service() -> ResearchService:
    agent = FundamentalAgent(ServiceTestProvider(), periods=2)
    orchestrator = ResearchOrchestrator(executor=RuleBasedResearchExecutor(agent))
    workflow = SingleSymbolResearchWorkflow(orchestrator)
    return ResearchService(single_symbol_workflow=workflow)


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
