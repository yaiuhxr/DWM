"""Thread-safe analytics TTL cache with instant per-dataset invalidation."""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Any, Callable, Optional, Tuple


class AnalyticsCache:
    """In-memory bounded LRU+TTL cache partitioned by dataset_id."""

    def __init__(self, max_entries: int = 256, default_ttl: int = 300) -> None:
        self._lock = threading.RLock()
        self._store: "OrderedDict[str, Tuple[float, str, Any]]" = OrderedDict()
        self._max_entries = max_entries
        self._default_ttl = default_ttl
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Optional[Any]:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                self.misses += 1
                return None
            expires_at, _dataset_id, value = entry
            if now >= expires_at:
                self._store.pop(key, None)
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            return value

    def set(self, key: str, value: Any, dataset_id: str, ttl: Optional[int] = None) -> None:
        expires_at = time.monotonic() + (ttl if ttl is not None else self._default_ttl)
        with self._lock:
            self._store[key] = (expires_at, dataset_id, value)
            self._store.move_to_end(key)
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)

    def get_or_compute(
        self,
        key: str,
        dataset_id: str,
        compute: Callable[[], Any],
        ttl: Optional[int] = None,
    ) -> Any:
        cached = self.get(key)
        if cached is not None:
            return cached
        value = compute()
        self.set(key, value, dataset_id=dataset_id, ttl=ttl)
        return value

    def invalidate_dataset(self, dataset_id: str) -> int:
        with self._lock:
            keys_to_drop = [k for k, (_, ds_id, _) in self._store.items() if ds_id == dataset_id]
            for k in keys_to_drop:
                self._store.pop(k, None)
            return len(keys_to_drop)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "entries": len(self._store),
                "max_entries": self._max_entries,
                "hits": self.hits,
                "misses": self.misses,
            }


analytics_cache = AnalyticsCache()
dataframe_cache = AnalyticsCache(max_entries=16, default_ttl=600)
