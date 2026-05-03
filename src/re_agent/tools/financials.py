from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from re_agent.data.models import FinancialMetric, StatementType


class FinancialToolError(RuntimeError):
    """财务工具层无法生成稳定结果时抛出。"""


class StatementMetricsProvider(Protocol):
    """提供三表归一化指标的 Provider 协议。"""

    def get_statement_metrics(self, symbol: str, statement_type: StatementType) -> list[FinancialMetric]:
        """返回指定三表的归一化指标。"""


@dataclass(frozen=True)
class CoreMetricDefinition:
    """Agent 关心的核心财务指标定义。"""

    key: str
    label: str
    aliases: tuple[str, ...]


INCOME_CORE_METRICS = (
    CoreMetricDefinition(
        key="total_operating_revenue",
        label="营业总收入",
        aliases=("TOTAL_OPERATE_INCOME", "TOTAL_OPERATING_REVENUE", "营业总收入"),
    ),
    CoreMetricDefinition(
        key="operating_revenue",
        label="营业收入",
        aliases=("OPERATE_INCOME", "OPERATING_REVENUE", "营业收入"),
    ),
    CoreMetricDefinition(
        key="operating_profit",
        label="营业利润",
        aliases=("OPERATE_PROFIT", "OPERATING_PROFIT", "营业利润"),
    ),
    CoreMetricDefinition(
        key="total_profit",
        label="利润总额",
        aliases=("TOTAL_PROFIT", "利润总额"),
    ),
    CoreMetricDefinition(
        key="net_profit",
        label="净利润",
        aliases=("NETPROFIT", "NET_PROFIT", "净利润"),
    ),
    CoreMetricDefinition(
        key="attributable_net_profit",
        label="归母净利润",
        aliases=("PARENT_NETPROFIT", "PARENT_NET_PROFIT", "归属于母公司股东的净利润", "归母净利润"),
    ),
    CoreMetricDefinition(
        key="deducted_attributable_net_profit",
        label="扣非归母净利润",
        aliases=("DEDUCT_PARENT_NETPROFIT", "DEDUCTED_PARENT_NETPROFIT", "扣非归母净利润"),
    ),
    CoreMetricDefinition(
        key="basic_eps",
        label="基本每股收益",
        aliases=("BASIC_EPS", "基本每股收益"),
    ),
)

BALANCE_SHEET_CORE_METRICS = (
    CoreMetricDefinition(
        key="total_assets",
        label="总资产",
        aliases=("TOTAL_ASSETS", "总资产"),
    ),
    CoreMetricDefinition(
        key="monetary_funds",
        label="货币资金",
        aliases=("MONETARYFUNDS", "MONETARY_FUNDS", "货币资金"),
    ),
    CoreMetricDefinition(
        key="accounts_receivable",
        label="应收账款",
        aliases=("ACCOUNTS_RECE", "ACCOUNTS_RECEIVABLE", "应收账款"),
    ),
    CoreMetricDefinition(
        key="inventory",
        label="存货",
        aliases=("INVENTORY", "存货"),
    ),
    CoreMetricDefinition(
        key="total_current_assets",
        label="流动资产合计",
        aliases=("TOTAL_CURRENT_ASSETS", "TOTAL_CUR_ASSETS", "流动资产合计"),
    ),
    CoreMetricDefinition(
        key="total_liabilities",
        label="总负债",
        aliases=("TOTAL_LIABILITIES", "TOTAL_LIABILITY", "负债合计", "总负债"),
    ),
    CoreMetricDefinition(
        key="total_current_liabilities",
        label="流动负债合计",
        aliases=("TOTAL_CURRENT_LIAB", "TOTAL_CURRENT_LIABILITIES", "流动负债合计"),
    ),
    CoreMetricDefinition(
        key="parent_equity",
        label="归母权益",
        aliases=("TOTAL_PARENT_EQUITY", "PARENT_EQUITY", "归属于母公司股东权益合计", "归母权益"),
    ),
    CoreMetricDefinition(
        key="total_equity",
        label="所有者权益合计",
        aliases=("TOTAL_EQUITY", "TOTAL_OWNER_EQUITY", "所有者权益合计"),
    ),
)

CASH_FLOW_CORE_METRICS = (
    CoreMetricDefinition(
        key="cash_received_from_sales",
        label="销售商品、提供劳务收到的现金",
        aliases=("SALES_SERVICES", "CASH_RECEIVE_SALE", "销售商品、提供劳务收到的现金"),
    ),
    CoreMetricDefinition(
        key="cash_paid_for_goods",
        label="购买商品、接受劳务支付的现金",
        aliases=("BUY_SERVICES", "CASH_PAY_BUY_GOODS", "购买商品、接受劳务支付的现金"),
    ),
    CoreMetricDefinition(
        key="operating_cash_flow",
        label="经营活动现金流量净额",
        aliases=("NETCASH_OPERATE", "NET_CASH_OPERATE", "经营活动现金流量净额"),
    ),
    CoreMetricDefinition(
        key="investing_cash_flow",
        label="投资活动现金流量净额",
        aliases=("NETCASH_INVEST", "NET_CASH_INVEST", "投资活动现金流量净额"),
    ),
    CoreMetricDefinition(
        key="financing_cash_flow",
        label="筹资活动现金流量净额",
        aliases=("NETCASH_FINANCE", "NET_CASH_FINANCE", "筹资活动现金流量净额"),
    ),
    CoreMetricDefinition(
        key="net_cash_increase",
        label="现金及现金等价物净增加额",
        aliases=("NET_INCREASE_CCE", "NETCASH_EQUIVALENT_INC", "现金及现金等价物净增加额"),
    ),
)

_CORE_METRICS_BY_STATEMENT = {
    StatementType.INCOME: INCOME_CORE_METRICS,
    StatementType.BALANCE_SHEET: BALANCE_SHEET_CORE_METRICS,
    StatementType.CASH_FLOW: CASH_FLOW_CORE_METRICS,
}


def get_recent_income_metrics(provider: StatementMetricsProvider, symbol: str, periods: int = 8) -> dict:
    """提取最近 N 期核心利润表指标。"""
    return get_recent_core_statement_metrics(provider, symbol, StatementType.INCOME, periods)


def get_recent_balance_sheet_metrics(provider: StatementMetricsProvider, symbol: str, periods: int = 8) -> dict:
    """提取最近 N 期核心资产负债表指标。"""
    return get_recent_core_statement_metrics(provider, symbol, StatementType.BALANCE_SHEET, periods)


def get_recent_cash_flow_metrics(provider: StatementMetricsProvider, symbol: str, periods: int = 8) -> dict:
    """提取最近 N 期核心现金流量表指标。"""
    return get_recent_core_statement_metrics(provider, symbol, StatementType.CASH_FLOW, periods)


def build_financial_report_summary(provider: StatementMetricsProvider, symbol: str, periods: int = 8) -> dict:
    """输出适合 Agent 消费的结构化财报摘要。"""
    requested_periods = _validate_periods(periods)
    income = get_recent_income_metrics(provider, symbol, requested_periods)
    balance_sheet = get_recent_balance_sheet_metrics(provider, symbol, requested_periods)
    cash_flow = get_recent_cash_flow_metrics(provider, symbol, requested_periods)

    return {
        "symbol": symbol,
        "periods_requested": requested_periods,
        "income": income,
        "balance_sheet": balance_sheet,
        "cash_flow": cash_flow,
        "quality_notes": _build_quality_notes((income, balance_sheet, cash_flow)),
    }


def get_recent_core_statement_metrics(
    provider: StatementMetricsProvider,
    symbol: str,
    statement_type: StatementType,
    periods: int = 8,
) -> dict:
    """按报告期聚合三表指标，并计算同比、环比和趋势。"""
    requested_periods = _validate_periods(periods)
    definitions = _CORE_METRICS_BY_STATEMENT.get(statement_type)
    if definitions is None:
        raise FinancialToolError(f"不支持的报表类型：{statement_type}")

    metrics = provider.get_statement_metrics(symbol, statement_type)
    statement_metrics = [metric for metric in metrics if metric.statement_type is statement_type]
    period_groups = _group_metrics_by_period(statement_metrics)
    selected_periods = sorted(period_groups, reverse=True)[:requested_periods]
    snapshots = [
        _build_period_snapshot(
            period_end=period_end,
            metrics=period_groups[period_end],
            definitions=definitions,
        )
        for period_end in selected_periods
    ]
    _attach_change_and_trend_fields(snapshots, definitions)

    available_periods = sorted(period_groups, reverse=True)
    return {
        "symbol": symbol,
        "statement_type": statement_type.value,
        "periods_requested": requested_periods,
        "periods_returned": len(snapshots),
        "available_periods": [_date_to_text(period_end) for period_end in available_periods],
        "core_metric_keys": [definition.key for definition in definitions],
        "periods": snapshots,
    }


def _validate_periods(periods: int) -> int:
    if periods < 1:
        raise FinancialToolError("periods 必须大于等于 1")
    if periods > 20:
        raise FinancialToolError("periods 不能超过 20，避免工具输出过大")
    return periods


def _group_metrics_by_period(metrics: list[FinancialMetric]) -> dict[date, list[FinancialMetric]]:
    groups: dict[date, list[FinancialMetric]] = {}
    for metric in metrics:
        groups.setdefault(metric.period_end, []).append(metric)
    return groups


def _build_period_snapshot(
    period_end: date,
    metrics: list[FinancialMetric],
    definitions: tuple[CoreMetricDefinition, ...],
) -> dict:
    metric_index = {_normalize_metric_name(metric.metric): metric for metric in metrics}
    first_metric = metrics[0] if metrics else None
    extracted: dict[str, dict] = {}
    missing: list[str] = []

    for definition in definitions:
        matched_metric = _find_metric(metric_index, definition)
        if matched_metric is None:
            missing.append(definition.key)
            continue
        extracted[definition.key] = {
            "label": definition.label,
            "source_metric": matched_metric.metric,
            "value": matched_metric.value,
            "unit": matched_metric.unit,
            "yoy": None,
            "qoq": None,
            "trend": None,
        }

    return {
        "period_end": _date_to_text(period_end),
        "fiscal_year": first_metric.fiscal_year if first_metric else period_end.year,
        "fiscal_period": first_metric.fiscal_period if first_metric else None,
        "filed_at": _date_to_text(first_metric.filed_at) if first_metric else None,
        "metrics": extracted,
        "missing_core_metrics": missing,
    }


def _find_metric(metric_index: dict[str, FinancialMetric], definition: CoreMetricDefinition) -> FinancialMetric | None:
    for alias in definition.aliases:
        metric = metric_index.get(_normalize_metric_name(alias))
        if metric is not None:
            return metric
    return None


def _attach_change_and_trend_fields(snapshots: list[dict], definitions: tuple[CoreMetricDefinition, ...]) -> None:
    for definition in definitions:
        values_by_period: dict[str, float] = {}
        fiscal_period_by_period: dict[str, str | None] = {}
        for snapshot in snapshots:
            point = snapshot["metrics"].get(definition.key)
            if point is None:
                continue
            values_by_period[snapshot["period_end"]] = point["value"]
            fiscal_period_by_period[snapshot["period_end"]] = snapshot.get("fiscal_period")

        chronological_periods = sorted(values_by_period)
        trend = _classify_trend([values_by_period[period] for period in chronological_periods])

        for index, snapshot in enumerate(snapshots):
            point = snapshot["metrics"].get(definition.key)
            if point is None:
                continue

            point["qoq"] = _comparison_payload(
                current_period=snapshot["period_end"],
                current_value=point["value"],
                comparison=_find_previous_period_value(snapshots, index, definition.key),
                basis="previous_reported_period",
            )
            point["yoy"] = _comparison_payload(
                current_period=snapshot["period_end"],
                current_value=point["value"],
                comparison=_find_same_period_last_year_value(
                    current_period=snapshot["period_end"],
                    current_fiscal_period=fiscal_period_by_period.get(snapshot["period_end"]),
                    values_by_period=values_by_period,
                    fiscal_period_by_period=fiscal_period_by_period,
                ),
                basis="same_period_last_year",
            )
            point["trend"] = trend


def _find_previous_period_value(snapshots: list[dict], current_index: int, metric_key: str) -> tuple[str, float] | None:
    for snapshot in snapshots[current_index + 1 :]:
        point = snapshot["metrics"].get(metric_key)
        if point is not None:
            return snapshot["period_end"], point["value"]
    return None


def _find_same_period_last_year_value(
    current_period: str,
    current_fiscal_period: str | None,
    values_by_period: dict[str, float],
    fiscal_period_by_period: dict[str, str | None],
) -> tuple[str, float] | None:
    current_date = date.fromisoformat(current_period)
    try:
        same_day_last_year = current_date.replace(year=current_date.year - 1)
    except ValueError:
        same_day_last_year = current_date.replace(year=current_date.year - 1, day=28)

    exact_period = _date_to_text(same_day_last_year)
    if exact_period in values_by_period:
        return exact_period, values_by_period[exact_period]

    for period_text, value in values_by_period.items():
        period_date = date.fromisoformat(period_text)
        if period_date.year != current_date.year - 1:
            continue
        if current_fiscal_period and fiscal_period_by_period.get(period_text) == current_fiscal_period:
            return period_text, value
        if (period_date.month, period_date.day) == (current_date.month, current_date.day):
            return period_text, value
    return None


def _comparison_payload(
    current_period: str,
    current_value: float,
    comparison: tuple[str, float] | None,
    basis: str,
) -> dict | None:
    if comparison is None:
        return None
    comparison_period, comparison_value = comparison
    change = _safe_change_ratio(current_value, comparison_value)
    if change is None:
        return None
    return {
        "basis": basis,
        "current_period": current_period,
        "comparison_period": comparison_period,
        "change": change,
        "change_percent": change * 100,
    }


def _safe_change_ratio(current_value: float, comparison_value: float) -> float | None:
    if comparison_value == 0:
        return None
    return (current_value - comparison_value) / abs(comparison_value)


def _classify_trend(values: list[float]) -> str:
    if len(values) < 3:
        return "insufficient_data"

    changes: list[float] = []
    for previous, current in zip(values, values[1:]):
        change = _safe_change_ratio(current, previous)
        if change is not None:
            changes.append(change)

    if len(changes) < 2:
        return "insufficient_data"

    recent_changes = changes[-2:]
    if all(change >= 0.03 for change in recent_changes):
        return "improving"
    if all(change <= -0.03 for change in recent_changes):
        return "weakening"
    if all(abs(change) < 0.03 for change in changes):
        return "stable"
    return "mixed"


def _build_quality_notes(statement_summaries: tuple[dict, ...]) -> list[str]:
    notes: list[str] = []
    for summary in statement_summaries:
        if summary["periods_returned"] == 0:
            notes.append(f"{summary['statement_type']} 未返回可用报告期")
            continue
        latest = summary["periods"][0]
        if latest["missing_core_metrics"]:
            missing = ", ".join(latest["missing_core_metrics"])
            notes.append(f"{summary['statement_type']} 最近一期缺少核心字段：{missing}")
    return notes


def _normalize_metric_name(value: str) -> str:
    return value.strip().upper()


def _date_to_text(value: date | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()
