import threading
import time
from datetime import timedelta

from pyvlara.Cache.Drivers.BaseStore import BaseStore


class ArrayStore(BaseStore):
    """Process-local cache store; entries are not shared across workers."""

    def __init__(self):
        self._items: dict[str, tuple[float | None, str]] = {}
        self._lock = threading.RLock()

    def get(self, key: str, default=None):
        key = self.validate_key(key)
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return default
            expires_at, payload = item
            if expires_at is not None and expires_at <= time.time():
                self._items.pop(key, None)
                return default
        return self.decode(payload)

    def put(
        self,
        key: str,
        value,
        ttl: int | float | timedelta | None = None,
    ) -> None:
        key = self.validate_key(key)
        expires_at = self.expires_at(ttl)
        payload = self.encode(value)
        with self._lock:
            self._items[key] = (expires_at, payload)

    def forget(self, key: str) -> bool:
        key = self.validate_key(key)
        with self._lock:
            return self._items.pop(key, None) is not None

    def clear(self) -> int:
        with self._lock:
            count = len(self._items)
            self._items.clear()
            return count
