from __future__ import annotations

from datetime import date

from re_agent.data.models import Market, StatementType
from re_agent.data.providers.akshare_provider import AkShareProvider
from re_agent.data.symbols import infer_cn_exchange, normalize_cn_symbol
from re_agent.storage.cache import JsonFileCache


class FakeFrame:
    def __init__(self, records: list[dict]) -> None:
        self.records = records

    def to_dict(self, orient: str) -> list[dict]:
        assert orient == "records"
        return self.records


class FakeAkShare:
    def __init__(self) -> None:
        self.company_calls = 0

    def stock_individual_info_em(self, symbol: str) -> FakeFrame:
        self.company_calls += 1
        assert symbol == "600519"
        return FakeFrame(
            [
                {"item": "股票简称", "value": "贵州茅台"},
                {"item": "行业", "value": "酿酒行业"},
            ]
        )

    def stock_financial_analysis_indicator(self, symbol: str, start_year: str) -> FakeFrame:
        assert symbol == "600519"
        assert start_year == "2020"
        return FakeFrame(
            [
                {
                    "日期": "2024-12-31",
                    "每股收益(元)": "59.49",
                    "销售毛利率(%)": "91.80",
                    "非数值字段": "贵州茅台",
                }
            ]
        )

    def stock_zh_a_hist(self, symbol: str, period: str, start_date: str, end_date: str, adjust: str) -> FakeFrame:
        assert symbol == "600519"
        assert period == "daily"
        assert start_date == "20240101"
        assert end_date == "20240131"
        assert adjust == "qfq"
        return FakeFrame(
            [
                {
                    "日期": "2024-01-02",
                    "开盘": "1720.00",
                    "最高": "1735.00",
                    "最低": "1701.00",
                    "收盘": "1726.00",
                    "成交量": "28300",
                    "成交额": "4880000000",
                    "涨跌幅": "1.20",
                    "换手率": "0.23",
                }
            ]
        )

    def stock_profit_sheet_by_report_em(self, symbol: str) -> FakeFrame:
        assert symbol == "SH600519"
        return FakeFrame(
            [
                {
                    "SECURITY_CODE": "600519",
                    "REPORT_DATE": "2024-12-31 00:00:00",
                    "REPORT_TYPE": "年报",
                    "NOTICE_DATE": "2025-04-02 00:00:00",
                    "CURRENCY": "CNY",
                    "TOTAL_OPERATE_INCOME": 170899000000,
                    "TOTAL_OPERATE_INCOME_YOY": "15.20",
                    "BASIC_EPS": "68.45",
                }
            ]
        )

    def stock_balance_sheet_by_report_em(self, symbol: str) -> FakeFrame:
        assert symbol == "SH600519"
        return FakeFrame(
            [
                {
                    "SECURITY_CODE": "600519",
                    "REPORT_DATE": "2024-12-31 00:00:00",
                    "REPORT_TYPE": "年报",
                    "NOTICE_DATE": "2025-04-02 00:00:00",
                    "CURRENCY": "CNY",
                    "TOTAL_ASSETS": 280000000000,
                }
            ]
        )

    def stock_cash_flow_sheet_by_report_em(self, symbol: str) -> FakeFrame:
        assert symbol == "SH600519"
        return FakeFrame(
            [
                {
                    "SECURITY_CODE": "600519",
                    "REPORT_DATE": "2024-12-31 00:00:00",
                    "REPORT_TYPE": "年报",
                    "NOTICE_DATE": "2025-04-02 00:00:00",
                    "CURRENCY": "CNY",
                    "NETCASH_OPERATE": 78000000000,
                }
            ]
        )


def test_cn_symbol_normalization_and_exchange_inference() -> None:
    assert normalize_cn_symbol("SH600519") == "600519"
    assert normalize_cn_symbol("600519.SH") == "600519"
    assert infer_cn_exchange("600519") == "SH"
    assert infer_cn_exchange("000001") == "SZ"
    assert infer_cn_exchange("430047") == "BJ"


def test_akshare_provider_normalizes_company_financials_and_prices() -> None:
    provider = AkShareProvider(ak_module=FakeAkShare())

    company = provider.get_company("600519.SH")
    assert company.symbol == "600519"
    assert company.market is Market.CN
    assert company.name == "贵州茅台"
    assert company.exchange == "SH"

    metrics = provider.get_financial_metrics("600519")
    assert len(metrics) == 2
    assert metrics[0].statement_type is StatementType.FINANCIAL_INDICATOR
    assert metrics[0].period_end == date(2024, 12, 31)
    assert metrics[0].metric == "每股收益(元)"
    assert metrics[0].value == 59.49
    assert metrics[0].unit == "CNY/share"
    assert metrics[1].metric == "销售毛利率(%)"
    assert metrics[1].unit == "%"

    bars = provider.get_price_history(
        "600519",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
        adjust="qfq",
    )
    assert len(bars) == 1
    assert bars[0].trade_date == date(2024, 1, 2)
    assert bars[0].close == 1726.00
    assert bars[0].volume == 28300

    income_metrics = provider.get_statement_metrics("600519", StatementType.INCOME)
    assert len(income_metrics) == 3
    assert income_metrics[0].metric == "TOTAL_OPERATE_INCOME"
    assert income_metrics[0].value == 170899000000
    assert income_metrics[0].unit == "CNY"
    assert income_metrics[0].period_end == date(2024, 12, 31)
    assert income_metrics[0].fiscal_period == "年报"
    assert income_metrics[0].filed_at == date(2025, 4, 2)
    assert income_metrics[1].metric == "TOTAL_OPERATE_INCOME_YOY"
    assert income_metrics[1].unit == "%"
    assert income_metrics[2].metric == "BASIC_EPS"
    assert income_metrics[2].unit == "CNY/share"

    all_statement_metrics = provider.get_all_statement_metrics("600519")
    assert {metric.statement_type for metric in all_statement_metrics} == {
        StatementType.INCOME,
        StatementType.BALANCE_SHEET,
        StatementType.CASH_FLOW,
    }


def test_akshare_provider_uses_json_file_cache(tmp_path) -> None:
    fake_ak = FakeAkShare()
    provider = AkShareProvider(ak_module=fake_ak, cache=JsonFileCache(root_dir=tmp_path))

    first = provider.get_company("600519")
    second = provider.get_company("600519")

    assert first == second
    assert fake_ak.company_calls == 1
