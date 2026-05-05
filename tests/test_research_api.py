from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient

from re_agent.api.main import create_app
from re_agent.api.routes.research import get_research_service
from re_agent.services import ResearchRequest


@dataclass(frozen=True)
class FakeResearchResult:
    symbol: str
    objective: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "objective": self.objective,
            "scope": "single_symbol",
            "rating": "constructive",
            "confidence": 0.8,
            "thesis": f"{self.symbol}：测试结论。",
            "findings": [],
            "open_questions": [],
            "context": {},
            "plan": {"tasks": []},
        }


class FakeResearchService:
    def generate_single_symbol_report(self, request: ResearchRequest) -> FakeResearchResult:
        if request.market != "CN":
            raise ValueError("当前版本仅支持 A股市场 CN")
        return FakeResearchResult(symbol=request.symbol, objective=request.objective)


def test_single_symbol_research_route_returns_service_payload() -> None:
    app = create_app()
    app.dependency_overrides[get_research_service] = lambda: FakeResearchService()
    client = TestClient(app)

    response = client.post(
        "/research/single-symbol",
        json={
            "symbol": "600519",
            "objective": "判断是否值得进入长期观察池",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["symbol"] == "600519"
    assert payload["rating"] == "constructive"
    assert payload["objective"] == "判断是否值得进入长期观察池"


def test_single_symbol_research_route_maps_value_error_to_400() -> None:
    app = create_app()
    app.dependency_overrides[get_research_service] = lambda: FakeResearchService()
    client = TestClient(app)

    response = client.post(
        "/research/single-symbol",
        json={
            "symbol": "AAPL",
            "market": "US",
        },
    )

    assert response.status_code == 400
    assert "仅支持 A股市场 CN" in response.json()["detail"]
