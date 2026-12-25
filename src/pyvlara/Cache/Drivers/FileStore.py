import hashlib
import json
import os
import tempfile
import time
from datetime import timedelta
from pathlib import Path

from pyvlara.Cache.Drivers.BaseStore import BaseStore


class FileStore(BaseStore):
    """JSON-backed file cache with atomic replacement for concurrent readers."""

    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()
        self.path.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _key_hash(key: str) -> str:
        return hashlib.sha256(key.encode("utf-8")).hexdigest()

    def _file_path(self, key: str) -> Path:
        return self.path / f"{self._key_hash(key)}.cache"

    def get(self, key: str, default=None):
        key = self.validate_key(key)
        target = self._file_path(key)
        try:
            record = json.loads(target.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return default

        if not isinstance(record, dict) or record.get("key") != key:
            raise ValueError(f"Invalid cache entry at [{target}].")

        expires_at = record.get("expires_at")
        if expires_at is not None:
            if not isinstance(expires_at, (int, float)):
                raise ValueError(f"Invalid expiration in cache entry [{target}].")
            if expires_at <= time.time():
                return default

        payload = record.get("payload")
        if not isinstance(payload, str):
            raise ValueError(f"Invalid payload in cache entry [{target}].")
        return self.decode(payload)

    def put(
        self,
        key: str,
        value,
        ttl: int | float | timedelta | None = None,
    ) -> None:
        key = self.validate_key(key)
        expires_at = self.expires_at(ttl)
        record = json.dumps(
            {
                "key": key,
                "expires_at": expires_at,
                "payload": self.encode(value),
            },
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        target = self._file_path(key)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path,
                prefix=f".{self._key_hash(key)}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                temporary.write(record)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, target)
            temporary_path = None
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def forget(self, key: str) -> bool:
        key = self.validate_key(key)
        try:
            self._file_path(key).unlink()
            return True
        except FileNotFoundError:
            return False

    def clear(self) -> int:
        count = 0
        for entry in self.path.glob("*.cache"):
            if entry.is_file():
                entry.unlink()
                count += 1
        return count
