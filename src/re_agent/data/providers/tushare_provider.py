from __future__ import annotations

from re_agent.data.models import CompanyIdentity, FilingDocument, FinancialMetric
from re_agent.data.providers.base import FinancialDataProvider


class TushareProvider(FinancialDataProvider):
    """Placeholder for A-share structured financial statements via Tushare."""

    def __init__(self, token: str | None = None) -> None:
        self.token = token

    def get_company(self, symbol: str) -> CompanyIdentity:
        raise NotImplementedError

    def get_recent_filings(self, symbol: str, forms: set[str] | None = None) -> list[FilingDocument]:
        raise NotImplementedError

    def get_financial_metrics(self, symbol: str) -> list[FinancialMetric]:
        raise NotImplementedError

