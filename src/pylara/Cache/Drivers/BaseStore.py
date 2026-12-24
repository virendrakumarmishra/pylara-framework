import json
import math
import time
from abc import ABC, abstractmethod
from datetime import timedelta


class BaseStore(ABC):
    @staticmethod
    def validate_key(key: str) -> str:
        if not isinstance(key, str) or not key:
            raise ValueError("Cache keys must be non-empty strings.")
        return key

    @staticmethod
    def expires_at(ttl: int | float | timedelta | None) -> float | None:
        if ttl is None:
            return None
        if isinstance(ttl, timedelta):
            seconds = ttl.total_seconds()
        elif isinstance(ttl, (int, float)) and not isinstance(ttl, bool):
            seconds = float(ttl)
        else:
            raise TypeError("Cache TTL must be seconds, timedelta, or None.")

        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Cache TTL must be a finite, non-negative duration.")
        return time.time() + seconds

    @staticmethod
    def encode(value) -> str:
        return json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )

    @staticmethod
    def decode(payload: str):
        return json.loads(payload)

    @abstractmethod
    def get(self, key: str, default=None):
        raise NotImplementedError

    @abstractmethod
    def put(self, key: str, value, ttl: int | float | timedelta | None = None) -> None:
        raise NotImplementedError

    @abstractmethod
    def forget(self, key: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def clear(self) -> int:
        raise NotImplementedError
