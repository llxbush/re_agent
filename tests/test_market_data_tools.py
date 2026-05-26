from __future__ import annotations

from datetime import date

import pytest

from re_agent.data.models import Market, PriceBar
from re_agent.tools.market_data import (
    MarketDataToolError,
    build_daily_k_summary,
    get_daily_k_bars,
)


class FakeDailyPriceProvider:
    def __init__(self, bars: list[PriceBar]) -> None:
        self.bars = bars
        self.calls: list[dict] = []

    def get_price_history(
        self,
        symbol: str,
        start_date: date | None = None,
        end_date: date | None = None,
        adjust: str = "qfq",
    ) -> list[PriceBar]:
        self.calls.append(
            {
                "symbol": symbol,
                "start_date": start_date,
                "end_date": end_date,
                "adjust": adjust,
            }
        )
        return [
            bar
            for bar in self.bars
            if (start_date is None or bar.trade_date >= start_date)
            and (end_date is None or bar.trade_date <= end_date)
        ]


def test_get_daily_k_bars_returns_bounded_ascending_bars() -> None:
    provider = FakeDailyPriceProvider(_bars())

    payload = get_daily_k_bars(
        provider,
        "SH600519",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 6),
        adjust="hfq",
        max_bars=3,
    )

    assert provider.calls == [
        {
            "symbol": "600519",
            "start_date": date(2024, 1, 1),
            "end_date": date(2024, 1, 6),
            "adjust": "hfq",
        }
    ]
    assert payload["symbol"] == "600519"
    assert payload["adjust"] == "hfq"
    assert payload["bars_returned"] == 3
    assert payload["bar_order"] == "ascending"
    assert [bar["trade_date"] for bar in payload["bars"]] == [
        "2024-01-04",
        "2024-01-05",
        "2024-01-06",
    ]
    assert payload["bars"][-1]["close"] == 14.0


def test_build_daily_k_summary_calculates_agent_friendly_statistics() -> None:
    provider = FakeDailyPriceProvider(_bars())

    summary = build_daily_k_summary(
        provider,
        "600519",
        periods=6,
        end_date=date(2024, 1, 6),
        include_bars=3,
    )

    assert summary["symbol"] == "600519"
    assert summary["periods_returned"] == 6
    assert summary["date_range"] == {"start": "2024-01-01", "end": "2024-01-06"}
    assert summary["latest_bar"]["trade_date"] == "2024-01-06"
    assert summary["latest_bar"]["close"] == 14.0
    assert summary["latest_change"]["change"] == -1.0
    assert summary["latest_change"]["change_percent"] == -6.666667
    assert summary["range_performance"]["change"] == 4.0
    assert summary["range_performance"]["change_percent"] == 40.0
    assert summary["range_performance"]["high"] == 16.0
    assert summary["range_performance"]["low"] == 9.5
    assert summary["range_performance"]["amplitude_percent"] == 65.0
    assert summary["range_performance"]["max_drawdown_percent"] == -16.666667
    assert summary["moving_averages"] == {"ma5": 12.4}
    assert summary["turnover"]["average_volume_5"] == 1300.0
    assert summary["turnover"]["average_amount_5"] == 16300.0
    assert summary["volatility"]["daily_return_volatility_percent"] is not None
    assert [bar["trade_date"] for bar in summary["recent_bars"]] == [
        "2024-01-04",
        "2024-01-05",
        "2024-01-06",
    ]


def test_build_daily_k_summary_rejects_empty_data_and_oversized_output() -> None:
    provider = FakeDailyPriceProvider([])

    with pytest.raises(MarketDataToolError, match="未找到"):
        build_daily_k_summary(provider, "600519", periods=2, end_date=date(2024, 1, 6))

    with pytest.raises(MarketDataToolError, match="periods 不能超过"):
        build_daily_k_summary(provider, "600519", periods=261)


def test_get_daily_k_bars_reports_null_and_zero_fields_separately() -> None:
    bars = [
        PriceBar(
            symbol="600519",
            market=Market.CN,
            trade_date=date(2024, 1, 1),
            open=10.0,
            high=10.5,
            low=9.5,
            close=10.0,
            volume=None,
            amount=None,
            source="fake",
        ),
        PriceBar(
            symbol="600519",
            market=Market.CN,
            trade_date=date(2024, 1, 10),
            open=11.0,
            high=11.5,
            low=10.5,
            close=11.0,
            volume=0,
            amount=0,
            source="fake",
        ),
    ]

    payload = get_daily_k_bars(
        FakeDailyPriceProvider(bars),
        "600519",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 10),
        max_bars=2,
    )

    assert payload["data_quality"] == [
        "1/2 根日 K 的成交量为 NULL",
        "1/2 根日 K 的成交量为 0",
        "1/2 根日 K 的成交额为 NULL",
        "1/2 根日 K 的成交额为 0",
        "1 处日 K 日期间隔超过 4 个自然日，可能来自长假、停牌或数据缺口",
    ]


def _bars() -> list[PriceBar]:
    closes = [10.0, 11.0, 12.0, 10.0, 15.0, 14.0]
    highs = [10.5, 11.5, 12.5, 10.5, 16.0, 15.0]
    lows = [9.5, 10.5, 11.5, 9.8, 14.0, 13.5]
    return [
        PriceBar(
            symbol="600519",
            market=Market.CN,
            trade_date=date(2024, 1, index + 1),
            open=close - 0.2,
            high=highs[index],
            low=lows[index],
            close=close,
            volume=1000 + index * 100,
            amount=(1000 + index * 100) * close,
            turnover_rate=0.1 + index * 0.01,
            source="fake",
        )
        for index, close in enumerate(closes)
    ]
