import hashlib
import re
import time
from datetime import timedelta

from pyvlara.Cache.Drivers.BaseStore import BaseStore


class DatabaseStore(BaseStore):
    """Database cache store; its table must be created by a migration."""

    def __init__(self, connection, table: str = "cache_entries"):
        if not isinstance(table, str) or not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*",
            table,
        ):
            raise ValueError(
                "Cache table names may contain only letters, digits, and underscores."
            )
        self.connection = connection
        self.table = table

    @staticmethod
    def _key_hash(key: str) -> str:
        return hashlib.sha256(key.encode("utf-8")).hexdigest()

    def _assert_key_matches(self, key: str, row: dict) -> None:
        if row.get("cache_key") != key:
            raise RuntimeError("Cache key hash collision detected.")

    def get(self, key: str, default=None):
        key = self.validate_key(key)
        key_hash = self._key_hash(key)
        rows = self.connection.select(
            f"SELECT cache_key, payload, expires_at FROM {self.table} WHERE key_hash = ?",
            [key_hash],
        )
        if not rows:
            return default

        row = rows[0]
        self._assert_key_matches(key, row)
        expires_at = row.get("expires_at")
        if expires_at is not None and float(expires_at) <= time.time():
            self.connection.statement(
                f"DELETE FROM {self.table} WHERE key_hash = ? AND cache_key = ? "
                "AND expires_at <= ?",
                [key_hash, key, time.time()],
            )
            return default
        return self.decode(row["payload"])

    def put(
        self,
        key: str,
        value,
        ttl: int | float | timedelta | None = None,
    ) -> None:
        key = self.validate_key(key)
        expires_at = self.expires_at(ttl)
        payload = self.encode(value)
        key_hash = self._key_hash(key)

        existing = self.connection.select(
            f"SELECT cache_key FROM {self.table} WHERE key_hash = ?",
            [key_hash],
        )
        if existing and existing[0]["cache_key"] != key:
            raise RuntimeError("Cache key hash collision detected.")

        values = [key_hash, key, payload, expires_at]
        if self.connection.driver_name == "mysql":
            sql = (
                f"INSERT INTO {self.table} (key_hash, cache_key, payload, expires_at) "
                "VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE "
                "payload = VALUES(payload), expires_at = VALUES(expires_at)"
            )
        elif self.connection.driver_name in {"sqlite", "pgsql", "postgres", "postgresql"}:
            sql = (
                f"INSERT INTO {self.table} (key_hash, cache_key, payload, expires_at) "
                "VALUES (?, ?, ?, ?) ON CONFLICT (key_hash) DO UPDATE SET "
                "cache_key = excluded.cache_key, payload = excluded.payload, "
                "expires_at = excluded.expires_at"
            )
        else:
            raise ValueError(
                f"Database cache is unsupported for [{self.connection.driver_name}]."
            )
        self.connection.statement(sql, values)

    def forget(self, key: str) -> bool:
        key = self.validate_key(key)
        key_hash = self._key_hash(key)
        rows = self.connection.select(
            f"SELECT cache_key FROM {self.table} WHERE key_hash = ?",
            [key_hash],
        )
        if not rows:
            return False
        self._assert_key_matches(key, rows[0])
        return bool(
            self.connection.statement(
                f"DELETE FROM {self.table} WHERE key_hash = ? AND cache_key = ?",
                [key_hash, key],
            )
        )

    def clear(self) -> int:
        return self.connection.statement(f"DELETE FROM {self.table}")
