from __future__ import annotations

from datetime import date

from re_agent.agents.fundamental import FundamentalAgent
from re_agent.data.models import FinancialMetric, Market, StatementType


class HealthyFundamentalProvider:
    def get_statement_metrics(self, symbol: str, statement_type: StatementType) -> list[FinancialMetric]:
        assert symbol == "600519"
        if statement_type is StatementType.INCOME:
            return [
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 100.0, date(2022, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 40.0, date(2022, 12, 31)),
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 120.0, date(2023, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 50.0, date(2023, 12, 31)),
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 150.0, date(2024, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 70.0, date(2024, 12, 31)),
            ]
        if statement_type is StatementType.BALANCE_SHEET:
            return [
                _metric(statement_type, "TOTAL_ASSETS", 400.0, date(2023, 12, 31)),
                _metric(statement_type, "TOTAL_LIABILITIES", 120.0, date(2023, 12, 31)),
                _metric(statement_type, "TOTAL_ASSETS", 500.0, date(2024, 12, 31)),
                _metric(statement_type, "TOTAL_LIABILITIES", 150.0, date(2024, 12, 31)),
            ]
        if statement_type is StatementType.CASH_FLOW:
            return [
                _metric(statement_type, "NETCASH_OPERATE", 45.0, date(2023, 12, 31)),
                _metric(statement_type, "NETCASH_OPERATE", 90.0, date(2024, 12, 31)),
            ]
        return []


class WeakFundamentalProvider:
    def get_statement_metrics(self, symbol: str, statement_type: StatementType) -> list[FinancialMetric]:
        assert symbol == "600519"
        if statement_type is StatementType.INCOME:
            return [
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 120.0, date(2023, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 60.0, date(2023, 12, 31)),
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 90.0, date(2024, 12, 31)),
                _metric(statement_type, "PARENT_NETPROFIT", 40.0, date(2024, 12, 31)),
            ]
        if statement_type is StatementType.BALANCE_SHEET:
            return [
                _metric(statement_type, "TOTAL_ASSETS", 100.0, date(2024, 12, 31)),
                _metric(statement_type, "TOTAL_LIABILITIES", 80.0, date(2024, 12, 31)),
            ]
        if statement_type is StatementType.CASH_FLOW:
            return [_metric(statement_type, "NETCASH_OPERATE", 10.0, date(2024, 12, 31))]
        return []


def test_fundamental_agent_returns_structured_positive_analysis() -> None:
    analysis = FundamentalAgent(HealthyFundamentalProvider(), periods=3).analyze("600519")

    assert analysis.symbol == "600519"
    assert analysis.rating == "positive"
    assert analysis.confidence > 0.7
    assert "基本面表现偏强" in analysis.thesis
    assert {finding.category for finding in analysis.strengths} >= {
        "growth",
        "profitability",
        "quality",
        "balance_sheet",
        "trend",
    }

    payload = analysis.to_dict()
    assert payload["source_summary"]["income"]["periods"][0]["period_end"] == "2024-12-31"
    assert payload["strengths"][0]["evidence"]


def test_fundamental_agent_flags_weak_growth_cash_quality_and_leverage() -> None:
    analysis = FundamentalAgent(WeakFundamentalProvider(), periods=2).analyze("600519")

    assert analysis.rating == "negative"
    assert {finding.category for finding in analysis.concerns} >= {
        "growth",
        "profitability",
        "quality",
        "balance_sheet",
    }
    assert any("利润质量" in finding.detail for finding in analysis.concerns)
    assert any("偿债压力" in finding.detail for finding in analysis.concerns)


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
