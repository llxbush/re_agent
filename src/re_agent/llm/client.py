from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx


class LLMError(RuntimeError):
    """LLM 调用失败。"""


@dataclass(frozen=True)
class LLMMessage:
    """单条聊天消息。"""

    role: str
    content: str

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


@dataclass(frozen=True)
class LLMRequest:
    """统一 LLM 请求。"""

    messages: list[LLMMessage]
    model: str | None = None
    temperature: float = 0.2
    max_tokens: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMUsage:
    """LLM token 用量。"""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None

    def to_dict(self) -> dict[str, int | None]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass(frozen=True)
class LLMResponse:
    """统一 LLM 响应。"""

    content: str
    model: str
    provider: str
    usage: LLMUsage = field(default_factory=LLMUsage)
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "content": self.content,
            "model": self.model,
            "provider": self.provider,
            "usage": self.usage.to_dict(),
        }


class LLMClient(Protocol):
    """统一 LLM 客户端协议。"""

    provider: str

    def complete(self, request: LLMRequest) -> LLMResponse:
        """执行一次聊天补全。"""


@dataclass(frozen=True)
class FakeLLMClient:
    """测试和未配置本地模型时使用的确定性 LLM。"""

    model: str = "fake-llm"
    provider: str = "fake"

    def complete(self, request: LLMRequest) -> LLMResponse:
        last_user = _last_message_content(request.messages, role="user")
        content = f"[fake llm] {last_user}" if last_user else "[fake llm] ok"
        return LLMResponse(
            content=content,
            model=request.model or self.model,
            provider=self.provider,
            usage=LLMUsage(
                prompt_tokens=sum(len(message.content) for message in request.messages),
                completion_tokens=len(content),
                total_tokens=sum(len(message.content) for message in request.messages)
                + len(content),
            ),
        )


class OpenAICompatibleLLMClient:
    """OpenAI chat/completions 兼容接口适配器。

    适用于 OpenAI-compatible 网关、vLLM、Ollama OpenAI endpoint、LM Studio、
    以及内部暴露同形协议的 RPC/HTTP 服务。
    """

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        chat_completions_path: str = "/chat/completions",
        provider: str = "openai-compatible",
        api_key: str | None = None,
        timeout_seconds: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.chat_completions_path = _normalize_path(chat_completions_path)
        self.model = model
        self.provider = provider
        self.api_key = api_key
        self._owns_client = http_client is None
        self._http_client = http_client or httpx.Client(timeout=timeout_seconds)

    def complete(self, request: LLMRequest) -> LLMResponse:
        _validate_request(request)
        payload: dict[str, Any] = {
            "model": request.model or self.model,
            "messages": [message.to_dict() for message in request.messages],
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        extra_body = request.metadata.get("extra_body")
        if isinstance(extra_body, dict):
            payload.update(extra_body)

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        extra_headers = request.metadata.get("headers")
        if isinstance(extra_headers, dict):
            headers.update({str(key): str(value) for key, value in extra_headers.items()})

        try:
            response = self._http_client.post(
                f"{self.base_url}{self.chat_completions_path}",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = _response_error_detail(exc.response)
            raise LLMError(f"LLM HTTP 调用失败：{exc.response.status_code} {detail}") from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"LLM HTTP 调用失败：{exc}") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMError("LLM 响应不是合法 JSON") from exc
        return _parse_openai_compatible_response(
            data,
            provider=self.provider,
            fallback_model=payload["model"],
        )

    def close(self) -> None:
        if self._owns_client:
            self._http_client.close()

    def __enter__(self) -> OpenAICompatibleLLMClient:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


def _parse_openai_compatible_response(
    data: dict[str, Any],
    *,
    provider: str,
    fallback_model: str,
) -> LLMResponse:
    try:
        choice = data["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError("LLM 响应格式不符合 chat/completions 协议") from exc

    usage = data.get("usage") or {}
    return LLMResponse(
        content=str(content),
        model=str(data.get("model") or fallback_model),
        provider=provider,
        usage=LLMUsage(
            prompt_tokens=_optional_int(usage.get("prompt_tokens")),
            completion_tokens=_optional_int(usage.get("completion_tokens")),
            total_tokens=_optional_int(usage.get("total_tokens")),
        ),
        raw=data,
    )


def _last_message_content(messages: list[LLMMessage], role: str) -> str:
    for message in reversed(messages):
        if message.role == role:
            return message.content
    return ""


def _validate_request(request: LLMRequest) -> None:
    if not request.messages:
        raise LLMError("LLM 请求 messages 不能为空")
    for message in request.messages:
        if not message.role.strip():
            raise LLMError("LLM 请求 message.role 不能为空")
        if not message.content.strip():
            raise LLMError("LLM 请求 message.content 不能为空")


def _normalize_path(path: str) -> str:
    normalized = path.strip()
    if not normalized:
        return "/chat/completions"
    return normalized if normalized.startswith("/") else f"/{normalized}"


def _response_error_detail(response: httpx.Response) -> str:
    text = response.text.strip()
    if not text:
        return response.reason_phrase
    return text[:500]


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)
