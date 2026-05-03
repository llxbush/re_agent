from __future__ import annotations

from re_agent.storage.cache import JsonFileCache


def test_json_file_cache_get_or_set(tmp_path) -> None:
    cache = JsonFileCache(root_dir=tmp_path)
    calls = {"count": 0}

    def loader() -> list[dict]:
        calls["count"] += 1
        return [{"symbol": "600519", "name": "贵州茅台"}]

    first = cache.get_or_set("akshare/company", "600519", loader)
    second = cache.get_or_set("akshare/company", "600519", loader)

    assert first == second
    assert calls["count"] == 1

    refreshed = cache.get_or_set("akshare/company", "600519", loader, force_refresh=True)
    assert refreshed == first
    assert calls["count"] == 2

