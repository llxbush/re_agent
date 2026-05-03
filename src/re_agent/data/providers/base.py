from __future__ import annotations

from abc import ABC, abstractmethod

from re_agent.data.models import CompanyIdentity, FilingDocument, FinancialMetric


class FinancialDataProvider(ABC):
    """Common interface for financial statement providers."""

    @abstractmethod
    def get_company(self, symbol: str) -> CompanyIdentity:
        """Return normalized company identity metadata."""

    @abstractmethod
    def get_recent_filings(self, symbol: str, forms: set[str] | None = None) -> list[FilingDocument]:
        """Return recent company filings or announcements."""

    @abstractmethod
    def get_financial_metrics(self, symbol: str) -> list[FinancialMetric]:
        """Return normalized financial statement metrics."""

