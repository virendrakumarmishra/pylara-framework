from datetime import timedelta
from pathlib import Path

from pyvlara.Cache.Drivers.BaseStore import BaseStore
from pyvlara.Cache.Drivers import ArrayStore, DatabaseStore, FileStore
from pyvlara.Database.Connection import Connection
from pyvlara.Support.Config import Config


class CacheManager:
    """Resolves configured cache stores and exposes the default cache API."""

    def __init__(self, app):
        self.app = app
        self._stores: dict[str, BaseStore] = {}

    def default_store_name(self) -> str:
        config = self.app.make(Config)
        return str(config.get("cache.default", "file")).lower()

    def store(self, name: str | None = None) -> BaseStore:
        store_name = (name or self.default_store_name()).lower()
        if store_name in self._stores:
            return self._stores[store_name]

        config = self.app.make(Config)
        store_config = config.get(f"cache.stores.{store_name}")
        if not isinstance(store_config, dict):
            raise ValueError(f"Cache store [{store_name}] is not configured.")

        driver = str(store_config.get("driver", store_name)).lower()
        if driver == "array":
            instance = ArrayStore()
        elif driver == "file":
            path = store_config.get(
                "path",
                str(self.app.base_path("storage/framework/cache/data")),
            )
            store_path = Path(path)
            if not store_path.is_absolute():
                store_path = self.app.base_path(str(store_path))
            instance = FileStore(store_path)
        elif driver == "database":
            table = store_config.get("table", "cache_entries")
            instance = DatabaseStore(self.app.make(Connection), table=table)
        else:
            raise ValueError(f"Unsupported cache driver [{driver}].")

        self._stores[store_name] = instance
        return instance

    def get(self, key: str, default=None):
        return self.store().get(key, default)

    def put(
        self,
        key: str,
        value,
        ttl: int | float | timedelta | None = None,
    ) -> None:
        self.store().put(key, value, ttl)

    def remember(self, key: str, ttl: int | float | timedelta | None, callback):
        if not callable(callback):
            raise TypeError("Cache remember callback must be callable.")
        missing = object()
        value = self.get(key, missing)
        if value is not missing:
            return value

        value = callback()
        self.put(key, value, ttl)
        return value

    def forget(self, key: str) -> bool:
        return self.store().forget(key)

    def clear(self, store: str | None = None) -> int:
        return self.store(store).clear()
