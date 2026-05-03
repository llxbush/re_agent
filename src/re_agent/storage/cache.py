from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable


class CacheMiss(KeyError):
    """缓存未命中时抛出。"""


@dataclass(frozen=True)
class JsonFileCache:
    """基于 JSON 文件的轻量缓存。

    第一版主要用来缓存外部数据源的原始 records，避免调试时反复请求 AkShare。
    """

    root_dir: Path = Path(".data/cache")

    def get(self, namespace: str, key: str, ttl_seconds: int | None = None) -> Any | None:
        path = self._path(namespace=namespace, key=key)
        if not path.exists():
            return None

        payload = json.loads(path.read_text(encoding="utf-8"))
        created_at = _parse_datetime(payload.get("created_at"))
        if ttl_seconds is not None and created_at is not None:
            if _now() - created_at > timedelta(seconds=ttl_seconds):
                return None
        return payload.get("value")

    def set(self, namespace: str, key: str, value: Any) -> None:
        path = self._path(namespace=namespace, key=key)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "created_at": _now().isoformat(),
            "namespace": namespace,
            "key": key,
            "value": value,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    def get_or_set(
        self,
        namespace: str,
        key: str,
        loader: Callable[[], Any],
        ttl_seconds: int | None = None,
        force_refresh: bool = False,
    ) -> Any:
        if not force_refresh:
            cached = self.get(namespace=namespace, key=key, ttl_seconds=ttl_seconds)
            if cached is not None:
                return cached

        value = loader()
        self.set(namespace=namespace, key=key, value=value)
        return value

    def _path(self, namespace: str, key: str) -> Path:
        safe_namespace = _safe_path_part(namespace)
        safe_key = _safe_path_part(key)
        return self.root_dir / safe_namespace / f"{safe_key}.json"


def _safe_path_part(value: str) -> str:
    return value.replace("/", "__").replace(":", "_").replace(" ", "_")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)

