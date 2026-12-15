"""LLM 结果 TTL 缓存：同一问题不重复烧 token（成本优化第一层）。"""

from __future__ import annotations

import hashlib
import threading
import time
from collections import OrderedDict
from typing import Any

from shopmind.core.config import settings


class TTLCache:
    """带过期时间与容量上限的进程内 LRU 缓存（线程安全）。"""

    def __init__(self, max_items: int = 512) -> None:
        self._max_items = max_items
        self._data: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Any | None:
        if settings.llm_cache_ttl_seconds <= 0:
            return None
        now = time.monotonic()
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                self.misses += 1
                return None
            expires_at, value = entry
            if expires_at < now:
                self._data.pop(key, None)
                self.misses += 1
                return None
            self._data.move_to_end(key)
            self.hits += 1
            return value

    def set(self, key: str, value: Any) -> None:
        if settings.llm_cache_ttl_seconds <= 0:
            return
        with self._lock:
            self._data[key] = (time.monotonic() + settings.llm_cache_ttl_seconds, value)
            self._data.move_to_end(key)
            while len(self._data) > self._max_items:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self.hits = 0
            self.misses = 0

    def stats(self) -> dict[str, Any]:
        with self._lock:
            total = self.hits + self.misses
            return {
                "hits": self.hits,
                "misses": self.misses,
                "hit_rate": round(self.hits / total, 4) if total else 0.0,
                "size": len(self._data),
            }


_intent_cache = TTLCache()


def get_intent_cache() -> TTLCache:
    return _intent_cache


def reset_intent_cache() -> None:
    _intent_cache.clear()


def cache_key(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


__all__ = ["TTLCache", "cache_key", "get_intent_cache", "reset_intent_cache"]
