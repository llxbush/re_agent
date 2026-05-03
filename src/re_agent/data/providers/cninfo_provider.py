from __future__ import annotations

from re_agent.data.models import CompanyIdentity, FilingDocument, FinancialMetric
from re_agent.data.providers.base import FinancialDataProvider


class CninfoProvider(FinancialDataProvider):
    """Placeholder for official A-share announcements and report documents.

    CNINFO is best treated as a source document provider. Structured metrics
    should still be normalized through the shared data models before use.
    """

    def get_company(self, symbol: str) -> CompanyIdentity:
        raise NotImplementedError

    def get_recent_filings(self, symbol: str, forms: set[str] | None = None) -> list[FilingDocument]:
        raise NotImplementedError

    def get_financial_metrics(self, symbol: str) -> list[FinancialMetric]:
        raise NotImplementedError

