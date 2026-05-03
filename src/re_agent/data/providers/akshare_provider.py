from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import isfinite
from typing import Any, Callable

from re_agent.data.models import CompanyIdentity, FilingDocument, FinancialMetric, Market, PriceBar, StatementType
from re_agent.data.providers.base import FinancialDataProvider, MarketDataProvider
from re_agent.data.symbols import infer_cn_exchange, normalize_cn_symbol
from re_agent.storage.cache import JsonFileCache


class AkShareError(RuntimeError):
    """AkShare 数据获取或归一化失败时抛出。"""


@dataclass
class AkShareProvider(FinancialDataProvider, MarketDataProvider):
    """基于 AkShare 的 A股数据 Provider。

    AkShare 很适合快速原型，但上游数据源可能变化。
    因此这里把 AkShare 封装在 adapter 后面，Agent 只消费归一化后的内部模型。
    """

    ak_module: Any | None = None
    financial_start_year: str = "2020"
    cache: JsonFileCache | None = None
    force_refresh: bool = False

    def __post_init__(self) -> None:
        if self.ak_module is None:
            try:
                import akshare as ak  # type: ignore[import-not-found]
            except ImportError as exc:
                raise AkShareError("未安装 AkShare，请执行：pip install -e '.[cn-data]'") from exc
            self.ak_module = ak

    def get_company(self, symbol: str) -> CompanyIdentity:
        code = normalize_cn_symbol(symbol)
        records = self._load_records(
            namespace="akshare/stock_individual_info_em",
            key=code,
            loader=lambda: self.ak_module.stock_individual_info_em(symbol=code),
        )
        values = _item_value_map(records)
        return CompanyIdentity(
            symbol=code,
            market=Market.CN,
            name=_string_or_none(values.get("股票简称") or values.get("股票名称")),
            exchange=infer_cn_exchange(code),
        )

    def get_recent_filings(self, symbol: str, forms: set[str] | None = None) -> list[FilingDocument]:
        return []

    def get_financial_metrics(self, symbol: str) -> list[FinancialMetric]:
        code = normalize_cn_symbol(symbol)
        records = self._load_records(
            namespace="akshare/stock_financial_analysis_indicator",
            key=f"{code}_start{self.financial_start_year}",
            loader=lambda: self.ak_module.stock_financial_analysis_indicator(symbol=code, start_year=self.financial_start_year),
        )

        metrics: list[FinancialMetric] = []
        for row in records:
            period_end = _parse_report_date(_first_present(row, ("日期", "报告期", "date", "report_date")))
            if period_end is None:
                continue

            for key, value in row.items():
                if key in {"日期", "报告期", "date", "report_date"}:
                    continue
                numeric = _float_or_none(value)
                if numeric is None:
                    continue
                metrics.append(
                    FinancialMetric(
                        symbol=code,
                        market=Market.CN,
                        statement_type=StatementType.FINANCIAL_INDICATOR,
                        metric=str(key),
                        value=numeric,
                        unit=_infer_unit(str(key)),
                        period_end=period_end,
                        fiscal_year=period_end.year,
                        source="akshare.stock_financial_analysis_indicator",
                        raw=dict(row),
                    )
                )

        return metrics

    def get_statement_metrics(self, symbol: str, statement_type: StatementType) -> list[FinancialMetric]:
        """获取利润表、资产负债表或现金流量表的归一化指标。"""
        if statement_type not in {
            StatementType.INCOME,
            StatementType.BALANCE_SHEET,
            StatementType.CASH_FLOW,
        }:
            raise AkShareError(f"不支持的三表类型：{statement_type}")

        code = normalize_cn_symbol(symbol)
        em_symbol = _to_em_symbol(code)
        function_name = _statement_function_name(statement_type)
        fetcher = getattr(self.ak_module, function_name)
        records = self._load_records(
            namespace=f"akshare/{function_name}",
            key=em_symbol,
            loader=lambda: fetcher(symbol=em_symbol),
        )

        metrics: list[FinancialMetric] = []
        for row in records:
            period_end = _parse_report_date(row.get("REPORT_DATE"))
            if period_end is None:
                continue

            for key, value in row.items():
                if key in _EM_STATEMENT_METADATA_COLUMNS:
                    continue
                numeric = _float_or_none(value)
                if numeric is None:
                    continue
                metrics.append(
                    FinancialMetric(
                        symbol=code,
                        market=Market.CN,
                        statement_type=statement_type,
                        metric=str(key),
                        value=numeric,
                        unit=_infer_em_statement_unit(str(key)),
                        period_end=period_end,
                        fiscal_year=period_end.year,
                        fiscal_period=_string_or_none(row.get("REPORT_TYPE") or row.get("REPORT_DATE_NAME")),
                        filed_at=_parse_report_date(row.get("NOTICE_DATE")),
                        source=f"akshare.{function_name}",
                        raw=dict(row),
                    )
                )

        return metrics

    def get_all_statement_metrics(self, symbol: str) -> list[FinancialMetric]:
        """获取利润表、资产负债表、现金流量表三张表的归一化指标。"""
        metrics: list[FinancialMetric] = []
        for statement_type in (StatementType.INCOME, StatementType.BALANCE_SHEET, StatementType.CASH_FLOW):
            metrics.extend(self.get_statement_metrics(symbol=symbol, statement_type=statement_type))
        return metrics

    def get_price_history(
        self,
        symbol: str,
        start_date: date | None = None,
        end_date: date | None = None,
        adjust: str = "",
    ) -> list[PriceBar]:
        code = normalize_cn_symbol(symbol)
        ak_start_date = _format_ak_date(start_date)
        ak_end_date = _format_ak_date(end_date)
        records = self._load_records(
            namespace="akshare/stock_zh_a_hist",
            key=f"{code}_daily_{ak_start_date}_{ak_end_date}_{adjust or 'none'}",
            loader=lambda: self.ak_module.stock_zh_a_hist(
                symbol=code,
                period="daily",
                start_date=ak_start_date,
                end_date=ak_end_date,
                adjust=adjust,
            ),
        )

        bars: list[PriceBar] = []
        for row in records:
            trade_date = _parse_report_date(_first_present(row, ("日期", "date")))
            if trade_date is None:
                continue
            bars.append(
                PriceBar(
                    symbol=code,
                    market=Market.CN,
                    trade_date=trade_date,
                    open=_required_float(row, "开盘"),
                    high=_required_float(row, "最高"),
                    low=_required_float(row, "最低"),
                    close=_required_float(row, "收盘"),
                    volume=_float_or_none(row.get("成交量")),
                    amount=_float_or_none(row.get("成交额")),
                    pct_change=_float_or_none(row.get("涨跌幅")),
                    turnover_rate=_float_or_none(row.get("换手率")),
                    source="akshare.stock_zh_a_hist",
                    raw=dict(row),
                )
            )

        return bars

    def _load_records(self, namespace: str, key: str, loader: Callable[[], Any]) -> list[dict[str, Any]]:
        if self.cache is None:
            return _records(loader())
        return self.cache.get_or_set(
            namespace=namespace,
            key=key,
            loader=lambda: _records(loader()),
            force_refresh=self.force_refresh,
        )


def _records(frame: Any) -> list[dict[str, Any]]:
    if frame is None:
        return []
    if isinstance(frame, list):
        return [dict(item) for item in frame]
    if hasattr(frame, "to_dict"):
        return [dict(item) for item in frame.to_dict("records")]
    raise AkShareError(f"不支持的 AkShare 数据结构：{type(frame)!r}")


def _item_value_map(frame: Any) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for row in _records(frame):
        item = row.get("item")
        if item is None:
            continue
        values[str(item)] = row.get("value")
    return values


def _first_present(row: dict[str, Any], keys: tuple[str, ...]) -> Any | None:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return None


def _parse_report_date(value: Any | None) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if len(text) == 8 and text.isdigit():
        return date.fromisoformat(f"{text[:4]}-{text[4:6]}-{text[6:]}")
    return date.fromisoformat(text[:10])


def _format_ak_date(value: date | None) -> str:
    if value is None:
        return "19700101"
    return value.strftime("%Y%m%d")


def _float_or_none(value: Any | None) -> float | None:
    if value in (None, "", "-", "--"):
        return None
    try:
        parsed = float(str(value).replace(",", "").replace("%", ""))
    except ValueError:
        return None
    if not isfinite(parsed):
        return None
    return parsed


def _required_float(row: dict[str, Any], key: str) -> float:
    value = _float_or_none(row.get(key))
    if value is None:
        raise AkShareError(f"缺少必要数值字段：{key}")
    return value


def _string_or_none(value: Any | None) -> str | None:
    if value in (None, ""):
        return None
    return str(value)


def _infer_unit(metric_name: str) -> str:
    if "%" in metric_name or "率" in metric_name:
        return "%"
    if "每股" in metric_name:
        return "CNY/share"
    if "元" in metric_name:
        return "CNY"
    return "raw"


_EM_STATEMENT_METADATA_COLUMNS = {
    "SECUCODE",
    "SECURITY_CODE",
    "SECURITY_NAME_ABBR",
    "ORG_CODE",
    "ORG_TYPE",
    "REPORT_DATE",
    "REPORT_TYPE",
    "REPORT_DATE_NAME",
    "SECURITY_TYPE_CODE",
    "NOTICE_DATE",
    "UPDATE_DATE",
    "CURRENCY",
    "OPINION_TYPE",
    "OSOPINION_TYPE",
}


def _to_em_symbol(symbol: str) -> str:
    exchange = infer_cn_exchange(symbol)
    code = normalize_cn_symbol(symbol)
    if exchange not in {"SH", "SZ", "BJ"}:
        raise AkShareError(f"无法推断东方财富股票代码前缀：{symbol}")
    return f"{exchange}{code}"


def _statement_function_name(statement_type: StatementType) -> str:
    mapping = {
        StatementType.INCOME: "stock_profit_sheet_by_report_em",
        StatementType.BALANCE_SHEET: "stock_balance_sheet_by_report_em",
        StatementType.CASH_FLOW: "stock_cash_flow_sheet_by_report_em",
    }
    return mapping[statement_type]


def _infer_em_statement_unit(metric_name: str) -> str:
    if metric_name.endswith("_YOY"):
        return "%"
    if metric_name in {"BASIC_EPS", "DILUTED_EPS"} or "EPS" in metric_name:
        return "CNY/share"
    return "CNY"
