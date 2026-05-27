from __future__ import annotations

import httpx

from re_agent.data.providers.quant_symbol_provider import QuantSymbolSearchProvider
from re_agent.tools.symbol_search import StockCandidate, search_stock_candidates


class FakeSymbolCandidateProvider:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def search_stock_candidates(
        self,
        query: str,
        *,
        market: str = "CN",
        limit: int = 5,
    ) -> list[StockCandidate]:
        self.calls.append({"query": query, "market": market, "limit": limit})
        return [
            StockCandidate(symbol="600809", name="山西汾酒", market=market, source="fake"),
            StockCandidate(symbol="", name="空代码", market=market, source="fake"),
        ]


def test_search_stock_candidates_delegates_to_provider_and_drops_empty_symbols() -> None:
    provider = FakeSymbolCandidateProvider()

    candidates = search_stock_candidates(provider, " 山西汾酒 ", market="cn", limit=3)

    assert provider.calls == [{"query": "山西汾酒", "market": "CN", "limit": 3}]
    assert [candidate.symbol for candidate in candidates] == ["600809"]
    assert candidates[0].name == "山西汾酒"


def test_quant_symbol_provider_leaves_missing_symbol_empty_for_tool_filtering(monkeypatch) -> None:
    def fake_get(url: str, *, params: dict, timeout: float) -> httpx.Response:
        request = httpx.Request("GET", url, params=params)
        return httpx.Response(
            200,
            json={
                "results": [
                    {"symbol": "600809", "name": "山西汾酒"},
                    {"symbol": None, "name": "缺失代码"},
                ]
            },
            request=request,
        )

    monkeypatch.setattr(httpx, "get", fake_get)
    provider = QuantSymbolSearchProvider(base_url="http://quant.local", timeout_seconds=3.0)

    candidates = search_stock_candidates(provider, "山西汾酒", limit=2)

    assert [candidate.symbol for candidate in candidates] == ["600809"]
