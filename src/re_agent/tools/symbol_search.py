from __future__ import annotations

from typing import Protocol

from re_agent.data.models import StockCandidate


class SymbolCandidateProvider(Protocol):
    """提供股票候选搜索的 Provider 协议。"""

    def search_stock_candidates(
        self,
        query: str,
        *,
        market: str = "CN",
        limit: int = 5,
    ) -> list[StockCandidate]:
        """按股票名称、简称或代码召回候选。"""
        ...


def search_stock_candidates(
    provider: SymbolCandidateProvider,
    query: str,
    *,
    market: str = "CN",
    limit: int = 5,
) -> list[StockCandidate]:
    """搜索股票候选，返回 Agent 可消费的结构化结果。"""
    normalized_query = query.strip()
    if not normalized_query:
        return []

    candidates = provider.search_stock_candidates(
        normalized_query,
        market=market.upper(),
        limit=limit,
    )
    return [candidate for candidate in candidates if candidate.symbol.strip()]
