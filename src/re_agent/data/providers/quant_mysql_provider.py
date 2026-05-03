from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from re_agent.data.models import CompanyIdentity, Market, PriceBar
from re_agent.data.providers.base import MarketDataProvider
from re_agent.data.symbols import normalize_cn_symbol


class QuantMysqlError(RuntimeError):
    """读取 quant MySQL 数据失败时抛出。"""


@dataclass(frozen=True)
class QuantMysqlMarketDataProvider(MarketDataProvider):
    """从 quant 项目的 MySQL 表读取已有 A股行情数据。

    这个 Provider 只读已有数据，不负责更新 MySQL。数据更新仍然交给 quant 项目的同步脚本。
    """

    database_url: str

    def get_company(self, symbol: str) -> CompanyIdentity:
        code = normalize_cn_symbol(symbol)
        query = """
        SELECT symbol, name, market, exchange_code
        FROM instruments
        WHERE symbol = :symbol
        LIMIT 1
        """
        rows = self._query(query, {"symbol": code})
        if not rows:
            raise QuantMysqlError(f"quant MySQL 中未找到股票：{code}")

        row = rows[0]
        return CompanyIdentity(
            symbol=str(row["symbol"]).zfill(6),
            market=Market.CN,
            name=row.get("name"),
            exchange=row.get("exchange_code"),
        )

    def get_price_history(
        self,
        symbol: str,
        start_date: date | None = None,
        end_date: date | None = None,
        adjust: str = "qfq",
    ) -> list[PriceBar]:
        code = normalize_cn_symbol(symbol)
        query = """
        SELECT
            i.symbol,
            b.trade_date,
            b.open,
            b.high,
            b.low,
            b.close,
            b.volume,
            b.amount,
            b.turnover,
            b.data_source
        FROM daily_bars b
        JOIN instruments i ON i.id = b.instrument_id
        WHERE i.symbol = :symbol
          AND b.adjust_type = :adjust
          AND (:start_date IS NULL OR b.trade_date >= :start_date)
          AND (:end_date IS NULL OR b.trade_date <= :end_date)
        ORDER BY b.trade_date ASC
        """
        rows = self._query(
            query,
            {
                "symbol": code,
                "adjust": adjust,
                "start_date": start_date,
                "end_date": end_date,
            },
        )
        return [_price_bar_from_row(row) for row in rows]

    def _query(self, query: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            from sqlalchemy import create_engine, text
        except ImportError as exc:
            raise QuantMysqlError("未安装 MySQL 读取依赖，请执行：pip install -e '.[mysql]'") from exc

        engine = create_engine(self.database_url, future=True)
        with engine.connect() as connection:
            result = connection.execute(text(query), params)
            return [dict(row._mapping) for row in result]


def _price_bar_from_row(row: dict[str, Any]) -> PriceBar:
    return PriceBar(
        symbol=str(row["symbol"]).zfill(6),
        market=Market.CN,
        trade_date=row["trade_date"],
        open=float(row["open"]),
        high=float(row["high"]),
        low=float(row["low"]),
        close=float(row["close"]),
        volume=_float_or_none(row.get("volume")),
        amount=_float_or_none(row.get("amount")),
        turnover_rate=_float_or_none(row.get("turnover")),
        source=row.get("data_source") or "quant_mysql",
        raw=dict(row),
    )


def _float_or_none(value: Any | None) -> float | None:
    if value is None:
        return None
    return float(value)

