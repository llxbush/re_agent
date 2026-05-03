from __future__ import annotations

from re_agent.data.models import CompanyIdentity, FilingDocument, FinancialMetric
from re_agent.data.providers.base import FinancialDataProvider


class CninfoProvider(FinancialDataProvider):
    """巨潮资讯公告和报告原文 Provider 占位模块。

    巨潮资讯更适合作为官方原文数据源。结构化指标仍然需要通过共享数据模型归一化后再使用。
    """

    def get_company(self, symbol: str) -> CompanyIdentity:
        raise NotImplementedError

    def get_recent_filings(self, symbol: str, forms: set[str] | None = None) -> list[FilingDocument]:
        raise NotImplementedError

    def get_financial_metrics(self, symbol: str) -> list[FinancialMetric]:
        raise NotImplementedError
