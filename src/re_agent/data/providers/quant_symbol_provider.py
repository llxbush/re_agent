from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from re_agent.data.models import StockCandidate


@dataclass(frozen=True)
class QuantSymbolSearchProvider:
    """通过 quant 的股票搜索 API 召回候选，最终消歧仍由 re_agent 完成。"""

    base_url: str = "http://127.0.0.1:8000"
    search_path: str = "/api/stocks/search"
    timeout_seconds: float = 10.0

    def search_stock_candidates(
        self,
        query: str,
        *,
        market: str = "CN",
        limit: int = 5,
    ) -> list[StockCandidate]:
        if market.upper() != "CN":
            return []
        endpoint = f"{self.base_url.rstrip('/')}/{self.search_path.lstrip('/')}"
        response = httpx.get(
            endpoint,
            params={"q": query, "limit": limit},
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
        rows = data.get("results", data) if isinstance(data, dict) else data
        if not isinstance(rows, list):
            return []
        return [_candidate_from_payload(row) for row in rows if isinstance(row, dict)]


def _candidate_from_payload(payload: dict[str, Any]) -> StockCandidate:
    raw_symbol = payload.get("symbol")
    symbol = str(raw_symbol).zfill(6) if raw_symbol else ""
    return StockCandidate(
        symbol=symbol,
        name=str(payload["name"]) if payload.get("name") else None,
        market=str(payload.get("market") or "CN"),
        source=str(payload.get("source") or "quant_search"),
    )
