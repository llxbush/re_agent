from __future__ import annotations

import json

import httpx
import pytest

from re_agent.llm import (
    FakeLLMClient,
    LLMError,
    LLMMessage,
    LLMRequest,
    OpenAICompatibleLLMClient,
)


def test_fake_llm_client_returns_deterministic_response() -> None:
    client = FakeLLMClient(model="fake-test")

    response = client.complete(
        LLMRequest(messages=[LLMMessage(role="user", content="你好")])
    )

    assert response.provider == "fake"
    assert response.model == "fake-test"
    assert response.content == "[fake llm] 你好"
    assert response.usage.total_tokens is not None


def test_openai_compatible_client_posts_chat_completion_payload() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url == "http://llm.local/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-key"
        payload = _json_payload(request)
        assert payload["model"] == "qwen-local"
        assert payload["messages"] == [{"role": "user", "content": "分析一下"}]
        return httpx.Response(
            200,
            json={
                "model": "qwen-local",
                "choices": [{"message": {"content": "好的"}}],
                "usage": {
                    "prompt_tokens": 4,
                    "completion_tokens": 2,
                    "total_tokens": 6,
                },
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenAICompatibleLLMClient(
        base_url="http://llm.local/v1",
        chat_completions_path="chat/completions",
        model="qwen-local",
        provider="vllm",
        api_key="test-key",
        http_client=http_client,
    )

    response = client.complete(
        LLMRequest(messages=[LLMMessage(role="user", content="分析一下")])
    )

    assert len(requests) == 1
    assert response.provider == "vllm"
    assert response.model == "qwen-local"
    assert response.content == "好的"
    assert response.usage.total_tokens == 6


def test_openai_compatible_client_rejects_unexpected_response_shape() -> None:
    http_client = httpx.Client(
        transport=httpx.MockTransport(lambda _request: httpx.Response(200, json={"choices": []}))
    )
    client = OpenAICompatibleLLMClient(
        base_url="http://llm.local/v1",
        model="qwen-local",
        http_client=http_client,
    )

    with pytest.raises(LLMError, match="响应格式"):
        client.complete(LLMRequest(messages=[LLMMessage(role="user", content="hello")]))


def test_openai_compatible_client_allows_provider_specific_metadata() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "http://llm.local/rpc/chat"
        assert request.headers["x-thread-id"] == "abc"
        payload = _json_payload(request)
        assert payload["stream"] is False
        assert payload["top_p"] == 0.8
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "metadata ok"}}]},
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenAICompatibleLLMClient(
        base_url="http://llm.local",
        chat_completions_path="/rpc/chat",
        model="qwen-local",
        http_client=http_client,
    )

    response = client.complete(
        LLMRequest(
            messages=[LLMMessage(role="user", content="hello")],
            metadata={
                "headers": {"x-thread-id": "abc"},
                "extra_body": {"stream": False, "top_p": 0.8},
            },
        )
    )

    assert response.content == "metadata ok"


def test_openai_compatible_client_surfaces_http_error_body() -> None:
    http_client = httpx.Client(
        transport=httpx.MockTransport(
            lambda _request: httpx.Response(401, text="bad api key")
        )
    )
    client = OpenAICompatibleLLMClient(
        base_url="http://llm.local/v1",
        model="qwen-local",
        http_client=http_client,
    )

    with pytest.raises(LLMError, match="401 bad api key"):
        client.complete(LLMRequest(messages=[LLMMessage(role="user", content="hello")]))


def test_openai_compatible_client_rejects_empty_messages() -> None:
    client = OpenAICompatibleLLMClient(
        base_url="http://llm.local/v1",
        model="qwen-local",
        http_client=httpx.Client(transport=httpx.MockTransport(lambda _request: httpx.Response(200))),
    )

    with pytest.raises(LLMError, match="messages 不能为空"):
        client.complete(LLMRequest(messages=[]))


def _json_payload(request: httpx.Request) -> dict:
    return json.loads(request.content.decode("utf-8"))
