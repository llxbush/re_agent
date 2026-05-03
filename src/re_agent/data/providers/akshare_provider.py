from __future__ import annotations

from re_agent.data.models import CompanyIdentity, FilingDocument, FinancialMetric
from re_agent.data.providers.base import FinancialDataProvider


class AkShareProvider(FinancialDataProvider):
    """Placeholder for A-share financial data through AkShare.

    AkShare is useful for fast prototyping, but its upstream sources can change.
    Keep it behind this adapter and normalize outputs before the agent sees them.
    """

    def get_company(self, symbol: str) -> CompanyIdentity:
        raise NotImplementedError

    def get_recent_filings(self, symbol: str, forms: set[str] | None = None) -> list[FilingDocument]:
        raise NotImplementedError

    def get_financial_metrics(self, symbol: str) -> list[FinancialMetric]:
        raise NotImplementedError

