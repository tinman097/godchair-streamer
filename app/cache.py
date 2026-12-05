import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.config import CACHE_TTL_SECONDS


class TTLCache:
    """Small in-process async cache so upstream APIs are not hammered."""

    def __init__(self, ttl: int = CACHE_TTL_SECONDS, max_entries: int = 512):
        self._ttl = ttl
        self._max_entries = max_entries
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = asyncio.Lock()

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at < time.monotonic():
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        if len(self._store) >= self._max_entries:
            oldest = min(self._store, key=lambda k: self._store[k][0])
            self._store.pop(oldest, None)
        self._store[key] = (time.monotonic() + self._ttl, value)

    async def resolve(self, key: str, loader: Callable[[], Awaitable[Any]]) -> Any:
        cached = self.get(key)
        if cached is not None:
            return cached
        async with self._lock:
            cached = self.get(key)
            if cached is not None:
                return cached
            value = await loader()
            self.set(key, value)
            return value


cache = TTLCache()
