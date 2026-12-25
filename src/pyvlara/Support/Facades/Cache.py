from datetime import timedelta

from pyvlara.Cache.CacheManager import CacheManager
from pyvlara.Support.helpers import app


class Cache:
    @staticmethod
    def store(name: str | None = None):
        return app(CacheManager).store(name)

    @staticmethod
    def get(key: str, default=None):
        return app(CacheManager).get(key, default)

    @staticmethod
    def put(
        key: str,
        value,
        ttl: int | float | timedelta | None = None,
    ) -> None:
        app(CacheManager).put(key, value, ttl)

    @staticmethod
    def remember(key: str, ttl: int | float | timedelta | None, callback):
        return app(CacheManager).remember(key, ttl, callback)

    @staticmethod
    def forget(key: str) -> bool:
        return app(CacheManager).forget(key)

    @staticmethod
    def clear(store: str | None = None) -> int:
        return app(CacheManager).clear(store)


__all__ = ["Cache"]
