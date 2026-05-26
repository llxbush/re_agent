from __future__ import annotations

from datetime import date, timedelta
from math import sqrt
from statistics import fmean, stdev
from typing import Protocol

from re_agent.data.models import PriceBar
from re_agent.data.symbols import normalize_cn_symbol


class MarketDataToolError(RuntimeError):
    """行情工具层无法生成稳定结果时抛出。"""


class DailyPriceProvider(Protocol):
    """提供归一化日 K 行情的 Provider 协议。"""

    def get_price_history(
        self,
        symbol: str,
        start_date: date | None = None,
        end_date: date | None = None,
        adjust: str = "qfq",
    ) -> list[PriceBar]:
        """返回归一化后的日线行情。"""


def get_daily_k_bars(
    provider: DailyPriceProvider,
    symbol: str,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    adjust: str = "qfq",
    max_bars: int = 260,
) -> dict:
    """读取一段真实日 K 明细，输出 Agent 友好的结构化数据。

    如果未传 `start_date`，默认按 `max_bars` 推导一个足够覆盖近期交易日的自然日窗口，
    避免对完整历史库做无边界扫描。
    """
    code = normalize_cn_symbol(symbol)
    requested_max_bars = _validate_max_bars(max_bars)
    effective_end = end_date or date.today()
    effective_start = start_date or _default_start_date(effective_end, requested_max_bars)
    if effective_start > effective_end:
        raise MarketDataToolError("start_date 不能晚于 end_date")

    bars = provider.get_price_history(
        code,
        start_date=effective_start,
        end_date=effective_end,
        adjust=adjust,
    )
    sorted_bars = _sort_bars(bars)
    selected_bars = sorted_bars[-requested_max_bars:]

    return {
        "symbol": code,
        "adjust": adjust,
        "start_date": _date_to_text(effective_start),
        "end_date": _date_to_text(effective_end),
        "bars_requested_limit": requested_max_bars,
        "bars_returned": len(selected_bars),
        "bar_order": "ascending",
        "bars": [_price_bar_to_dict(bar) for bar in selected_bars],
        "data_quality": _build_bar_quality_notes(
            bars=selected_bars,
            requested_bars=requested_max_bars,
        ),
    }


def build_daily_k_summary(
    provider: DailyPriceProvider,
    symbol: str,
    *,
    periods: int = 60,
    end_date: date | None = None,
    adjust: str = "qfq",
    include_bars: int = 20,
) -> dict:
    """读取近期日 K，并计算适合 LLM 消费的行情摘要。"""
    requested_periods = _validate_periods(periods)
    requested_include_bars = _validate_include_bars(include_bars)
    payload = get_daily_k_bars(
        provider,
        symbol,
        end_date=end_date,
        adjust=adjust,
        max_bars=requested_periods,
    )
    bars = [_dict_to_bar_dict(bar) for bar in payload["bars"]]
    if not bars:
        raise MarketDataToolError(f"未找到 {payload['symbol']} 的日 K 数据")

    latest = bars[-1]
    previous = bars[-2] if len(bars) >= 2 else None
    first = bars[0]
    closes = [bar["close"] for bar in bars]
    highs = [bar["high"] for bar in bars]
    lows = [bar["low"] for bar in bars]
    volumes = [bar["volume"] for bar in bars if bar["volume"] is not None]
    amounts = [bar["amount"] for bar in bars if bar["amount"] is not None]
    returns = _daily_close_returns(closes)

    return {
        "symbol": payload["symbol"],
        "adjust": adjust,
        "periods_requested": requested_periods,
        "periods_returned": len(bars),
        "date_range": {
            "start": bars[0]["trade_date"],
            "end": latest["trade_date"],
        },
        "latest_bar": latest,
        "previous_bar": previous,
        "latest_change": _change_summary(
            previous["close"] if previous else None,
            latest["close"],
            previous["trade_date"] if previous else None,
            latest["trade_date"],
        ),
        "range_performance": {
            "start_close": first["close"],
            "end_close": latest["close"],
            "change": _round(latest["close"] - first["close"]),
            "change_percent": _percent_change(first["close"], latest["close"]),
            "high": _round(max(highs)),
            "low": _round(min(lows)),
            "amplitude_percent": _ratio_percent(max(highs) - min(lows), first["close"]),
            "max_drawdown_percent": _max_drawdown_percent(closes),
        },
        "moving_averages": _moving_average_summary(closes),
        "turnover": {
            "latest_volume": latest["volume"],
            "average_volume_5": _average_tail(volumes, 5),
            "average_volume_20": _average_tail(volumes, 20),
            "latest_amount": latest["amount"],
            "average_amount_5": _average_tail(amounts, 5),
            "average_amount_20": _average_tail(amounts, 20),
        },
        "volatility": {
            "daily_return_volatility_percent": _return_volatility_percent(returns),
            "annualized_volatility_percent": _annualized_volatility_percent(returns),
        },
        "recent_bars": bars[-requested_include_bars:] if requested_include_bars else [],
        "bar_order": "ascending",
        "data_quality": payload["data_quality"],
    }


def _validate_periods(periods: int) -> int:
    if periods < 2:
        raise MarketDataToolError("periods 必须大于等于 2")
    if periods > 260:
        raise MarketDataToolError("periods 不能超过 260，避免工具输出过大")
    return periods


def _validate_include_bars(include_bars: int) -> int:
    if include_bars < 0:
        raise MarketDataToolError("include_bars 必须大于等于 0")
    if include_bars > 120:
        raise MarketDataToolError("include_bars 不能超过 120，避免工具输出过大")
    return include_bars


def _validate_max_bars(max_bars: int) -> int:
    if max_bars < 1:
        raise MarketDataToolError("max_bars 必须大于等于 1")
    if max_bars > 500:
        raise MarketDataToolError("max_bars 不能超过 500，避免工具输出过大")
    return max_bars


def _default_start_date(end_date: date, max_bars: int) -> date:
    return end_date - timedelta(days=max(90, max_bars * 3))


def _sort_bars(bars: list[PriceBar]) -> list[PriceBar]:
    return sorted(bars, key=lambda bar: bar.trade_date)


def _price_bar_to_dict(bar: PriceBar) -> dict:
    return {
        "symbol": bar.symbol,
        "trade_date": _date_to_text(bar.trade_date),
        "open": _round(bar.open),
        "high": _round(bar.high),
        "low": _round(bar.low),
        "close": _round(bar.close),
        "volume": _round_optional(bar.volume),
        "amount": _round_optional(bar.amount),
        "pct_change": _round_optional(bar.pct_change),
        "turnover_rate": _round_optional(bar.turnover_rate),
        "source": bar.source,
    }


def _dict_to_bar_dict(bar: dict) -> dict:
    return dict(bar)


def _build_bar_quality_notes(bars: list[PriceBar], requested_bars: int) -> list[str]:
    notes: list[str] = []
    if not bars:
        return ["未返回日 K 数据"]
    if len(bars) < requested_bars:
        notes.append(f"返回 {len(bars)} 根日 K，少于请求的 {requested_bars} 根")
    missing_volume_count = sum(1 for bar in bars if bar.volume is None)
    if missing_volume_count:
        notes.append(f"{missing_volume_count}/{len(bars)} 根日 K 的成交量为 NULL")
    zero_volume_count = sum(1 for bar in bars if bar.volume == 0)
    if zero_volume_count:
        notes.append(f"{zero_volume_count}/{len(bars)} 根日 K 的成交量为 0")
    missing_amount_count = sum(1 for bar in bars if bar.amount is None)
    if missing_amount_count:
        notes.append(f"{missing_amount_count}/{len(bars)} 根日 K 的成交额为 NULL")
    zero_amount_count = sum(1 for bar in bars if bar.amount == 0)
    if zero_amount_count:
        notes.append(f"{zero_amount_count}/{len(bars)} 根日 K 的成交额为 0")
    date_gap_note = _date_gap_note(bars)
    if date_gap_note:
        notes.append(date_gap_note)
    return notes


def _date_gap_note(bars: list[PriceBar]) -> str | None:
    if len(bars) < 2:
        return None
    gaps = [
        (current.trade_date - previous.trade_date).days
        for previous, current in zip(bars, bars[1:])
    ]
    large_gap_count = sum(1 for gap in gaps if gap > 4)
    if not large_gap_count:
        return None
    return (
        f"{large_gap_count} 处日 K 日期间隔超过 4 个自然日，"
        "可能来自长假、停牌或数据缺口"
    )


def _change_summary(
    previous_close: float | None,
    latest_close: float,
    previous_date: str | None,
    latest_date: str,
) -> dict:
    return {
        "comparison_period": previous_date,
        "latest_period": latest_date,
        "change": _round(latest_close - previous_close) if previous_close is not None else None,
        "change_percent": _percent_change(previous_close, latest_close),
    }


def _moving_average_summary(closes: list[float]) -> dict:
    return {
        f"ma{window}": _average_tail(closes, window)
        for window in (5, 10, 20, 60, 120, 250)
        if len(closes) >= window
    }


def _daily_close_returns(closes: list[float]) -> list[float]:
    returns: list[float] = []
    for previous, current in zip(closes, closes[1:]):
        if previous == 0:
            continue
        returns.append((current - previous) / previous)
    return returns


def _return_volatility_percent(returns: list[float]) -> float | None:
    if len(returns) < 2:
        return None
    return _round(stdev(returns) * 100)


def _annualized_volatility_percent(returns: list[float]) -> float | None:
    if len(returns) < 2:
        return None
    return _round(stdev(returns) * sqrt(252) * 100)


def _max_drawdown_percent(closes: list[float]) -> float | None:
    if not closes:
        return None
    peak = closes[0]
    max_drawdown = 0.0
    for close in closes:
        peak = max(peak, close)
        if peak == 0:
            continue
        max_drawdown = min(max_drawdown, (close - peak) / peak)
    return _round(max_drawdown * 100)


def _average_tail(values: list[float], window: int) -> float | None:
    if len(values) < window:
        return None
    return _round(fmean(values[-window:]))


def _percent_change(previous: float | None, current: float) -> float | None:
    if previous in (None, 0):
        return None
    return _round((current - previous) / previous * 100)


def _ratio_percent(numerator: float, denominator: float | None) -> float | None:
    if denominator in (None, 0):
        return None
    return _round(numerator / denominator * 100)


def _round(value: float) -> float:
    return round(float(value), 6)


def _round_optional(value: float | None) -> float | None:
    if value is None:
        return None
    return _round(value)


def _date_to_text(value: date | None) -> str | None:
    return value.isoformat() if value else None
