from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from re_agent.tools.financials import StatementMetricsProvider, build_financial_report_summary


@dataclass(frozen=True)
class FundamentalFinding:
    """基本面分析中的单条观察。"""

    category: str
    title: str
    detail: str
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FundamentalAnalysis:
    """基本面 Agent 输出给工作流或 LLM 的结构化结果。"""

    symbol: str
    rating: str
    confidence: float
    thesis: str
    strengths: list[FundamentalFinding]
    concerns: list[FundamentalFinding]
    watch_items: list[FundamentalFinding]
    source_summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """转换为可序列化结构，便于 API、工作流和提示词消费。"""
        return {
            "symbol": self.symbol,
            "rating": self.rating,
            "confidence": self.confidence,
            "thesis": self.thesis,
            "strengths": [_finding_to_dict(finding) for finding in self.strengths],
            "concerns": [_finding_to_dict(finding) for finding in self.concerns],
            "watch_items": [_finding_to_dict(finding) for finding in self.watch_items],
            "source_summary": self.source_summary,
        }


@dataclass(frozen=True)
class FundamentalAgent:
    """基于确定性财务工具的基本面分析 Agent。

    Agent 层负责解释工具层产出的事实摘要，但不直接依赖外部数据源字段。
    当前版本先输出可测试的规则化判断，后续可把 `to_dict()` 结果交给 LLM 生成自然语言报告。
    """

    financial_provider: StatementMetricsProvider
    periods: int = 8

    def analyze(self, symbol: str) -> FundamentalAnalysis:
        """生成单股票基本面分析结果。"""
        summary = build_financial_report_summary(self.financial_provider, symbol, periods=self.periods)
        signals = _extract_core_signals(summary)

        strengths: list[FundamentalFinding] = []
        concerns: list[FundamentalFinding] = []
        watch_items: list[FundamentalFinding] = []
        score = 0

        revenue_score, revenue_finding = _assess_growth_signal(
            category="growth",
            title="收入增长",
            metric=signals.get("revenue"),
            strong_threshold=0.15,
            moderate_threshold=0.05,
        )
        score += revenue_score
        _append_scored_finding(revenue_score, revenue_finding, strengths, concerns, watch_items)

        profit_score, profit_finding = _assess_growth_signal(
            category="profitability",
            title="归母净利润增长",
            metric=signals.get("attributable_net_profit"),
            strong_threshold=0.15,
            moderate_threshold=0.05,
        )
        score += profit_score
        _append_scored_finding(profit_score, profit_finding, strengths, concerns, watch_items)

        quality_score, quality_finding = _assess_cash_profit_quality(
            cash_flow_metric=signals.get("operating_cash_flow"),
            profit_metric=signals.get("attributable_net_profit"),
        )
        score += quality_score
        _append_scored_finding(quality_score, quality_finding, strengths, concerns, watch_items)

        leverage_score, leverage_finding = _assess_leverage(
            total_assets=signals.get("total_assets"),
            total_liabilities=signals.get("total_liabilities"),
        )
        score += leverage_score
        _append_scored_finding(leverage_score, leverage_finding, strengths, concerns, watch_items)

        trend_score, trend_finding = _assess_profit_trend(signals.get("attributable_net_profit"))
        score += trend_score
        _append_scored_finding(trend_score, trend_finding, strengths, concerns, watch_items)

        for note in summary["quality_notes"]:
            watch_items.append(
                FundamentalFinding(
                    category="data_quality",
                    title="数据完整性提示",
                    detail=note,
                )
            )

        rating = _rating_from_score(score, summary)
        confidence = _confidence_from_summary(summary)
        return FundamentalAnalysis(
            symbol=symbol,
            rating=rating,
            confidence=confidence,
            thesis=_build_thesis(symbol=symbol, rating=rating, score=score, confidence=confidence),
            strengths=strengths,
            concerns=concerns,
            watch_items=watch_items,
            source_summary=summary,
        )


def _extract_core_signals(summary: dict[str, Any]) -> dict[str, dict[str, Any] | None]:
    income_latest = _latest_period(summary["income"])
    balance_latest = _latest_period(summary["balance_sheet"])
    cash_flow_latest = _latest_period(summary["cash_flow"])

    return {
        "revenue": _first_metric(income_latest, ("total_operating_revenue", "operating_revenue")),
        "attributable_net_profit": _first_metric(income_latest, ("attributable_net_profit", "net_profit")),
        "operating_cash_flow": _first_metric(cash_flow_latest, ("operating_cash_flow",)),
        "total_assets": _first_metric(balance_latest, ("total_assets",)),
        "total_liabilities": _first_metric(balance_latest, ("total_liabilities",)),
    }


def _latest_period(statement_summary: dict[str, Any]) -> dict[str, Any] | None:
    periods = statement_summary.get("periods") or []
    if not periods:
        return None
    return periods[0]


def _first_metric(period: dict[str, Any] | None, keys: tuple[str, ...]) -> dict[str, Any] | None:
    if period is None:
        return None
    metrics = period.get("metrics") or {}
    for key in keys:
        metric = metrics.get(key)
        if metric is not None:
            return metric | {"metric_key": key, "period_end": period["period_end"]}
    return None


def _assess_growth_signal(
    category: str,
    title: str,
    metric: dict[str, Any] | None,
    strong_threshold: float,
    moderate_threshold: float,
) -> tuple[int, FundamentalFinding]:
    if metric is None:
        return 0, FundamentalFinding(category, title, "缺少该核心指标，暂不评分。")

    yoy = metric.get("yoy")
    trend = metric.get("trend")
    if yoy is None:
        return 0, FundamentalFinding(
            category=category,
            title=title,
            detail=f"{metric['label']}最近一期为 {_format_number(metric['value'])}，缺少可比同期数据。",
            evidence=_metric_evidence(metric),
        )

    change = yoy["change"]
    evidence = _metric_evidence(metric) | {"yoy_change_percent": yoy["change_percent"], "trend": trend}
    if change >= strong_threshold:
        return 2, FundamentalFinding(
            category=category,
            title=title,
            detail=f"{metric['label']}同比增长 {_format_percent(change)}，增长动能较强。",
            evidence=evidence,
        )
    if change >= moderate_threshold:
        return 1, FundamentalFinding(
            category=category,
            title=title,
            detail=f"{metric['label']}同比增长 {_format_percent(change)}，保持温和增长。",
            evidence=evidence,
        )
    if change <= -strong_threshold:
        return -2, FundamentalFinding(
            category=category,
            title=title,
            detail=f"{metric['label']}同比下降 {_format_percent(abs(change))}，需要重点解释下滑原因。",
            evidence=evidence,
        )
    if change <= -moderate_threshold:
        return -1, FundamentalFinding(
            category=category,
            title=title,
            detail=f"{metric['label']}同比下降 {_format_percent(abs(change))}，短期基本面承压。",
            evidence=evidence,
        )
    return 0, FundamentalFinding(
        category=category,
        title=title,
        detail=f"{metric['label']}同比变化 {_format_percent(change)}，整体接近稳定。",
        evidence=evidence,
    )


def _assess_cash_profit_quality(
    cash_flow_metric: dict[str, Any] | None,
    profit_metric: dict[str, Any] | None,
) -> tuple[int, FundamentalFinding]:
    if cash_flow_metric is None or profit_metric is None:
        return 0, FundamentalFinding("quality", "盈利现金含量", "缺少经营现金流或利润指标，暂不评分。")

    profit = profit_metric["value"]
    cash_flow = cash_flow_metric["value"]
    if profit <= 0:
        return 0, FundamentalFinding(
            category="quality",
            title="盈利现金含量",
            detail="最近一期利润为非正值，现金流与利润匹配度需要结合业务背景另行判断。",
            evidence={"profit": profit, "operating_cash_flow": cash_flow},
        )

    ratio = cash_flow / profit
    evidence = {
        "operating_cash_flow": cash_flow,
        "attributable_net_profit": profit,
        "cash_to_profit_ratio": ratio,
    }
    if ratio >= 1.0:
        return 2, FundamentalFinding(
            category="quality",
            title="盈利现金含量",
            detail=f"经营现金流为归母净利润的 {_format_ratio(ratio)}，利润现金含量较好。",
            evidence=evidence,
        )
    if ratio >= 0.7:
        return 1, FundamentalFinding(
            category="quality",
            title="盈利现金含量",
            detail=f"经营现金流为归母净利润的 {_format_ratio(ratio)}，现金回收基本匹配利润。",
            evidence=evidence,
        )
    return -2, FundamentalFinding(
        category="quality",
        title="盈利现金含量",
        detail=f"经营现金流仅为归母净利润的 {_format_ratio(ratio)}，需要警惕利润质量。",
        evidence=evidence,
    )


def _assess_leverage(
    total_assets: dict[str, Any] | None,
    total_liabilities: dict[str, Any] | None,
) -> tuple[int, FundamentalFinding]:
    if total_assets is None or total_liabilities is None:
        return 0, FundamentalFinding("balance_sheet", "资产负债结构", "缺少资产或负债核心指标，暂不评分。")

    assets = total_assets["value"]
    liabilities = total_liabilities["value"]
    if assets <= 0:
        return 0, FundamentalFinding("balance_sheet", "资产负债结构", "总资产为非正值，暂不评分。")

    ratio = liabilities / assets
    evidence = {"total_assets": assets, "total_liabilities": liabilities, "liability_to_asset_ratio": ratio}
    if ratio <= 0.4:
        return 1, FundamentalFinding(
            category="balance_sheet",
            title="资产负债结构",
            detail=f"资产负债率约 {_format_percent(ratio)}，财务杠杆偏低。",
            evidence=evidence,
        )
    if ratio >= 0.7:
        return -2, FundamentalFinding(
            category="balance_sheet",
            title="资产负债结构",
            detail=f"资产负债率约 {_format_percent(ratio)}，偿债压力需要重点跟踪。",
            evidence=evidence,
        )
    return 0, FundamentalFinding(
        category="balance_sheet",
        title="资产负债结构",
        detail=f"资产负债率约 {_format_percent(ratio)}，杠杆水平处于中性区间。",
        evidence=evidence,
    )


def _assess_profit_trend(metric: dict[str, Any] | None) -> tuple[int, FundamentalFinding]:
    if metric is None:
        return 0, FundamentalFinding("trend", "利润趋势", "缺少利润指标，暂不评分。")

    trend = metric.get("trend")
    evidence = _metric_evidence(metric) | {"trend": trend}
    if trend == "improving":
        return 1, FundamentalFinding(
            category="trend",
            title="利润趋势",
            detail="最近多个报告期利润趋势改善。",
            evidence=evidence,
        )
    if trend == "weakening":
        return -1, FundamentalFinding(
            category="trend",
            title="利润趋势",
            detail="最近多个报告期利润趋势转弱。",
            evidence=evidence,
        )
    return 0, FundamentalFinding(
        category="trend",
        title="利润趋势",
        detail="利润趋势暂未形成明确方向。",
        evidence=evidence,
    )


def _append_scored_finding(
    score: int,
    finding: FundamentalFinding,
    strengths: list[FundamentalFinding],
    concerns: list[FundamentalFinding],
    watch_items: list[FundamentalFinding],
) -> None:
    if score > 0:
        strengths.append(finding)
    elif score < 0:
        concerns.append(finding)
    else:
        watch_items.append(finding)


def _rating_from_score(score: int, summary: dict[str, Any]) -> str:
    if all(section["periods_returned"] == 0 for section in (summary["income"], summary["balance_sheet"], summary["cash_flow"])):
        return "insufficient_data"
    if score >= 5:
        return "positive"
    if score >= 2:
        return "constructive"
    if score <= -4:
        return "negative"
    if score <= -2:
        return "cautious"
    return "neutral"


def _confidence_from_summary(summary: dict[str, Any]) -> float:
    returned_sections = sum(
        1
        for section in (summary["income"], summary["balance_sheet"], summary["cash_flow"])
        if section["periods_returned"] > 0
    )
    latest_missing = 0
    latest_expected = 0
    for section in (summary["income"], summary["balance_sheet"], summary["cash_flow"]):
        if section["periods_returned"] == 0:
            continue
        latest = section["periods"][0]
        latest_missing += len(latest["missing_core_metrics"])
        latest_expected += len(section["core_metric_keys"])

    coverage = 0.0 if latest_expected == 0 else 1 - latest_missing / latest_expected
    confidence = 0.2 + returned_sections * 0.2 + coverage * 0.2
    return round(min(confidence, 0.95), 2)


def _build_thesis(symbol: str, rating: str, score: int, confidence: float) -> str:
    rating_text = {
        "positive": "基本面表现偏强",
        "constructive": "基本面具备建设性信号",
        "neutral": "基本面信号中性",
        "cautious": "基本面需要谨慎跟踪",
        "negative": "基本面压力较大",
        "insufficient_data": "财务数据不足",
    }[rating]
    return f"{symbol}：{rating_text}，规则评分 {score}，置信度 {confidence:.2f}。"


def _metric_evidence(metric: dict[str, Any]) -> dict[str, Any]:
    return {
        "metric_key": metric["metric_key"],
        "label": metric["label"],
        "period_end": metric["period_end"],
        "value": metric["value"],
        "unit": metric["unit"],
    }


def _finding_to_dict(finding: FundamentalFinding) -> dict[str, Any]:
    return {
        "category": finding.category,
        "title": finding.title,
        "detail": finding.detail,
        "evidence": finding.evidence,
    }


def _format_percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def _format_ratio(value: float) -> str:
    return f"{value:.2f}x"


def _format_number(value: float) -> str:
    abs_value = abs(value)
    if abs_value >= 100_000_000:
        return f"{value / 100_000_000:.2f} 亿"
    if abs_value >= 10_000:
        return f"{value / 10_000:.2f} 万"
    return f"{value:.2f}"
