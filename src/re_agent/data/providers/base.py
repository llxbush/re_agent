from __future__ import annotations

from abc import ABC, abstractmethod

from datetime import date

from re_agent.data.models import CompanyIdentity, FilingDocument, FinancialMetric, PriceBar


class FinancialDataProvider(ABC):
    """财务数据 Provider 的通用接口。"""

    @abstractmethod
    def get_company(self, symbol: str) -> CompanyIdentity:
        """返回归一化后的公司身份信息。"""

    @abstractmethod
    def get_recent_filings(self, symbol: str, forms: set[str] | None = None) -> list[FilingDocument]:
        """返回近期财报、公告或披露文件。"""

    @abstractmethod
    def get_financial_metrics(self, symbol: str) -> list[FinancialMetric]:
        """返回归一化后的财务指标。"""


class MarketDataProvider(ABC):
    """行情数据 Provider 的通用接口。"""

    @abstractmethod
    def get_price_history(
        self,
        symbol: str,
        start_date: date | None = None,
        end_date: date | None = None,
        adjust: str = "",
    ) -> list[PriceBar]:
        """返回归一化后的日线行情。"""
