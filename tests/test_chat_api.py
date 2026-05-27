from __future__ import annotations

from fastapi.testclient import TestClient

from re_agent.api.main import create_app
from re_agent.api.routes.chat import get_chat_service


class FakeChatResponse:
    def to_dict(self) -> dict:
        return {
            "status": "completed",
            "answer": "山西汾酒测试回答",
            "intent": "single_stock_research",
            "session_id": "s1",
            "resolved_entities": [
                {
                    "type": "stock",
                    "symbol": "600809",
                    "name": "山西汾酒",
                    "market": "CN",
                    "confidence": 1.0,
                    "source": "quant_search",
                }
            ],
            "need_clarification": False,
            "clarification": None,
            "tool_calls": [],
            "references": [],
            "memory_updates": [],
        }


class FakeChatService:
    def __init__(self) -> None:
        self.requests = []

    def chat(self, request):
        self.requests.append(request)
        return FakeChatResponse()


def test_chat_route_returns_chat_service_response() -> None:
    service = FakeChatService()
    app = create_app()
    app.dependency_overrides[get_chat_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/chat",
        json={
            "session_id": "s1",
            "message": "我觉得山西汾酒这只票不太行，你帮我看看？",
            "messages": [{"role": "user", "content": "你好"}],
            "context": {"source": "quant", "market": "CN"},
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["answer"] == "山西汾酒测试回答"
    assert payload["resolved_entities"][0]["symbol"] == "600809"
    assert service.requests[0].message == "我觉得山西汾酒这只票不太行，你帮我看看？"
    assert service.requests[0].session_id == "s1"
