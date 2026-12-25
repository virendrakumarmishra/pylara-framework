import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path


class SessionManager:
    COOKIE_NAME = "pyvlara_session"

    def __init__(
        self,
        storage_path: Path,
        driver: str = "file",
        lifetime_minutes: int = 120,
        connection=None,
        table: str = "sessions",
    ):
        if isinstance(lifetime_minutes, bool) or not isinstance(lifetime_minutes, int):
            raise TypeError("Session lifetime must be a positive integer number of minutes.")
        if lifetime_minutes <= 0:
            raise ValueError("Session lifetime must be a positive integer number of minutes.")
        if driver not in {"file", "database"}:
            raise ValueError(f"Unsupported session driver [{driver}].")
        if not isinstance(table, str) or not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*",
            table,
        ):
            raise ValueError(
                "Session table names may contain only letters, digits, and underscores."
            )
        if driver == "database" and connection is None:
            raise ValueError("A database connection is required for database sessions.")

        self.storage_path = Path(storage_path)
        if driver == "file":
            self.storage_path.mkdir(parents=True, exist_ok=True)
        self.driver = driver
        self.lifetime_minutes = lifetime_minutes
        self.connection = connection
        self.table = table
        self.id: str | None = None
        self._data: dict = {}
        self._started = False

    @property
    def lifetime_seconds(self) -> int:
        return self.lifetime_minutes * 60

    def start(self, session_id: str | None = None) -> None:
        self._started = False
        self.id = None
        self._data = {}

        if session_id and self._is_valid_id(session_id):
            self.id = session_id
            self._data = self._read(session_id)
            if self._data is None:
                self.id = None

        if self.id is None:
            self.id = secrets.token_hex(20)
            self._data = {}

        if "_token" not in self._data:
            self._data["_token"] = secrets.token_urlsafe(32)

        self._started = True

    @staticmethod
    def _is_valid_id(session_id: str) -> bool:
        return (
            isinstance(session_id, str)
            and re.fullmatch(r"[a-f0-9]{40}", session_id) is not None
        )

    def _file_path(self, session_id: str) -> Path:
        return self.storage_path / f"{session_id}.json"

    def _read(self, session_id: str) -> dict | None:
        if self.driver == "database":
            return self._read_from_database(session_id)
        return self._read_from_disk(session_id)

    def _read_from_disk(self, session_id: str) -> dict | None:
        path = self._file_path(session_id)
        try:
            if time.time() - path.stat().st_mtime >= self.lifetime_seconds:
                path.unlink(missing_ok=True)
                return None
        except FileNotFoundError:
            return None

        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Invalid session data in [{path}].")
        return data

    def _read_from_database(self, session_id: str) -> dict | None:
        rows = self.connection.select(
            f"SELECT payload, last_activity FROM {self.table} WHERE session_id = ?",
            [session_id],
        )
        if not rows:
            return None

        row = rows[0]
        if int(row["last_activity"]) + self.lifetime_seconds <= int(time.time()):
            self.connection.statement(
                f"DELETE FROM {self.table} WHERE session_id = ?",
                [session_id],
            )
            return None

        data = json.loads(row["payload"])
        if not isinstance(data, dict):
            raise ValueError(f"Invalid session data for session [{session_id}].")
        return data

    def save(self) -> None:
        if not self._started or not self.id:
            return
        # Age flash data: move "_flash.new" to "_flash.old" and purge expired keys.
        flash_meta = self._data.get("_flash", {"new": [], "old": []})
        for old_key in flash_meta.get("old", []):
            if old_key not in flash_meta.get("new", []):
                self._data.pop(old_key, None)

        self._data["_flash"] = {
            "old": list(flash_meta.get("new", [])),
            "new": [],
        }
        if self.driver == "database":
            self._write_to_database()
        else:
            self._write_to_disk()

    def _write_to_disk(self) -> None:
        target = self._file_path(self.id)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.storage_path,
                prefix=f".{self.id}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                json.dump(self._data, temporary, ensure_ascii=False)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, target)
            temporary_path = None
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _write_to_database(self) -> None:
        driver_name = self.connection.driver_name
        if driver_name == "mysql":
            sql = (
                f"INSERT INTO {self.table} (session_id, payload, last_activity) "
                "VALUES (?, ?, ?) ON DUPLICATE KEY UPDATE "
                "payload = VALUES(payload), last_activity = VALUES(last_activity)"
            )
        elif driver_name in {"sqlite", "pgsql", "postgres", "postgresql"}:
            sql = (
                f"INSERT INTO {self.table} (session_id, payload, last_activity) "
                "VALUES (?, ?, ?) ON CONFLICT (session_id) DO UPDATE SET "
                "payload = excluded.payload, last_activity = excluded.last_activity"
            )
        else:
            raise ValueError(f"Database sessions are unsupported for [{driver_name}].")

        self.connection.statement(
            sql,
            [self.id, json.dumps(self._data, ensure_ascii=False), int(time.time())],
        )

    def prune_expired(self) -> int:
        cutoff = int(time.time()) - self.lifetime_seconds
        if self.driver == "database":
            return self.connection.statement(
                f"DELETE FROM {self.table} WHERE last_activity <= ?",
                [cutoff],
            )

        removed = 0
        for path in self.storage_path.glob("*.json"):
            try:
                expired = path.stat().st_mtime <= cutoff
                if expired:
                    path.unlink()
                    removed += 1
            except FileNotFoundError:
                continue
        return removed

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def has(self, key: str) -> bool:
        return key in self._data and self._data[key] is not None

    def put(self, key: str, value) -> None:
        self._data[key] = value

    def forget(self, key: str) -> None:
        self._data.pop(key, None)

    def flash(self, key: str, value) -> None:
        """Store a value in the session for the current and immediately following request."""
        self._data[key] = value
        flash_meta = self._data.setdefault("_flash", {"new": [], "old": []})
        if key not in flash_meta["new"]:
            flash_meta["new"].append(key)

    def token(self) -> str:
        if "_token" not in self._data:
            self._data["_token"] = secrets.token_urlsafe(32)
        return self._data["_token"]

    def regenerate_token(self) -> str:
        self._data["_token"] = secrets.token_urlsafe(32)
        return self._data["_token"]

    def all(self) -> dict:
        return dict(self._data)
