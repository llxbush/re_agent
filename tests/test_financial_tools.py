from __future__ import annotations

from datetime import date

from re_agent.data.models import FinancialMetric, Market, StatementType
from re_agent.tools.financials import (
    build_financial_report_summary,
    get_recent_balance_sheet_metrics,
    get_recent_cash_flow_metrics,
    get_recent_income_metrics,
)


class FakeStatementProvider:
    def get_statement_metrics(self, symbol: str, statement_type: StatementType) -> list[FinancialMetric]:
        assert symbol == "600519"
        if statement_type is StatementType.INCOME:
            return [
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 100.0, date(2022, 12, 31), "年报"),
                _metric(statement_type, "PARENT_NETPROFIT", 50.0, date(2022, 12, 31), "年报"),
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 120.0, date(2023, 12, 31), "年报"),
                _metric(statement_type, "PARENT_NETPROFIT", 60.0, date(2023, 12, 31), "年报"),
                _metric(statement_type, "TOTAL_OPERATE_INCOME", 150.0, date(2024, 12, 31), "年报"),
                _metric(statement_type, "PARENT_NETPROFIT", 72.0, date(2024, 12, 31), "年报"),
            ]
        if statement_type is StatementType.BALANCE_SHEET:
            return [
                _metric(statement_type, "TOTAL_ASSETS", 300.0, date(2023, 12, 31), "年报"),
                _metric(statement_type, "TOTAL_LIABILITIES", 90.0, date(2023, 12, 31), "年报"),
                _metric(statement_type, "TOTAL_ASSETS", 360.0, date(2024, 12, 31), "年报"),
                _metric(statement_type, "TOTAL_LIABILITIES", 110.0, date(2024, 12, 31), "年报"),
            ]
        if statement_type is StatementType.CASH_FLOW:
            return [
                _metric(statement_type, "NETCASH_OPERATE", 80.0, date(2023, 12, 31), "年报"),
                _metric(statement_type, "NETCASH_INVEST", -30.0, date(2023, 12, 31), "年报"),
                _metric(statement_type, "NETCASH_OPERATE", 100.0, date(2024, 12, 31), "年报"),
                _metric(statement_type, "NETCASH_INVEST", -45.0, date(2024, 12, 31), "年报"),
            ]
        return []


def test_get_recent_income_metrics_extracts_core_fields_and_changes() -> None:
    summary = get_recent_income_metrics(FakeStatementProvider(), "600519", periods=3)

    assert summary["statement_type"] == "income"
    assert summary["periods_returned"] == 3
    assert summary["periods"][0]["period_end"] == "2024-12-31"

    revenue = summary["periods"][0]["metrics"]["total_operating_revenue"]
    assert revenue["label"] == "营业总收入"
    assert revenue["value"] == 150.0
    assert revenue["qoq"]["comparison_period"] == "2023-12-31"
    assert revenue["qoq"]["change_percent"] == 25.0
    assert revenue["yoy"]["comparison_period"] == "2023-12-31"
    assert revenue["trend"] == "improving"

    net_profit = summary["periods"][0]["metrics"]["attributable_net_profit"]
    assert net_profit["source_metric"] == "PARENT_NETPROFIT"
    assert net_profit["yoy"]["change_percent"] == 20.0


def test_get_recent_balance_sheet_and_cash_flow_metrics() -> None:
    provider = FakeStatementProvider()

    balance_sheet = get_recent_balance_sheet_metrics(provider, "600519", periods=2)
    assert balance_sheet["periods"][0]["metrics"]["total_assets"]["value"] == 360.0
    assert balance_sheet["periods"][0]["metrics"]["total_liabilities"]["qoq"]["change_percent"] == 22.22222222222222

    cash_flow = get_recent_cash_flow_metrics(provider, "600519", periods=2)
    assert cash_flow["periods"][0]["metrics"]["operating_cash_flow"]["value"] == 100.0
    assert cash_flow["periods"][0]["metrics"]["investing_cash_flow"]["value"] == -45.0


def test_build_financial_report_summary_is_agent_friendly() -> None:
    summary = build_financial_report_summary(FakeStatementProvider(), "600519", periods=2)

    assert summary["symbol"] == "600519"
    assert summary["income"]["statement_type"] == "income"
    assert summary["balance_sheet"]["statement_type"] == "balance_sheet"
    assert summary["cash_flow"]["statement_type"] == "cash_flow"
    assert summary["quality_notes"]


def _metric(
    statement_type: StatementType,
    metric: str,
    value: float,
    period_end: date,
    fiscal_period: str,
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
        fiscal_period=fiscal_period,
        filed_at=date(period_end.year + 1, 4, 1),
        source="fake",
    )
