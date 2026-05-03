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


@dataclass(frozen=True)
class CompanyIdentity:
    symbol: str
    market: Market
    name: str | None = None
    cik: str | None = None
    exchange: str | None = None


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
