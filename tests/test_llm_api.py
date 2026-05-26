from __future__ import annotations

from fastapi.testclient import TestClient

from re_agent.api.main import create_app
from re_agent.api.routes.llm import get_llm_service
from re_agent.llm import FakeLLMClient
from re_agent.services import LLMService


def test_llm_complete_route_returns_service_response() -> None:
    app = create_app()
    app.dependency_overrides[get_llm_service] = lambda: LLMService(
        client=FakeLLMClient(model="fake-route"),
        default_model="fake-route",
    )
    client = TestClient(app)

    response = client.post(
        "/llm/complete",
        json={"messages": [{"role": "user", "content": "跑通了吗"}]},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "fake"
    assert payload["model"] == "fake-route"
    assert payload["content"] == "[fake llm] 跑通了吗"
