from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any


class Market(str, Enum):
    CN = "CN"
    HK = "HK"
    US = "US"


class StatementType(str, Enum):
    INCOME = "income"
    BALANCE_SHEET = "balance_sheet"
    CASH_FLOW = "cash_flow"
    FINANCIAL_INDICATOR = "financial_indicator"


@dataclass(frozen=True)
class CompanyIdentity:
    symbol: str
    market: Market
    name: str | None = None
    cik: str | None = None
    exchange: str | None = None


@dataclass(frozen=True)
class StockCandidate:
    symbol: str
    name: str | None = None
    market: str = "CN"
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "name": self.name,
            "market": self.market,
            "source": self.source,
        }


@dataclass(frozen=True)
class FinancialMetric:
    symbol: str
    market: Market
    statement_type: StatementType
    metric: str
    value: float
    unit: str
    period_end: date
    fiscal_year: int | None = None
    fiscal_period: str | None = None
    form: str | None = None
    filed_at: date | None = None
    source: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FilingDocument:
    symbol: str
    market: Market
    accession_number: str
    form: str
    filed_at: date
    report_date: date | None
    primary_document: str | None
    source_url: str


@dataclass(frozen=True)
class PriceBar:
    symbol: str
    market: Market
    trade_date: date
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None
    amount: float | None = None
    pct_change: float | None = None
    turnover_rate: float | None = None
    source: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)
