import json
import os
import re
import secrets
import tempfile
import threading
import time
from pathlib import Path


_session_locks: dict[str, threading.RLock] = {}
_session_locks_guard = threading.Lock()


def _get_session_lock(key: str) -> threading.RLock:
    with _session_locks_guard:
        lock = _session_locks.get(key)
        if lock is None:
            lock = threading.RLock()
            _session_locks[key] = lock
        return lock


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
        self._baseline: dict = {}
        self._started = False

    @property
    def lifetime_seconds(self) -> int:
        return self.lifetime_minutes * 60

    def start(self, session_id: str | None = None) -> None:
        self._started = False
        self.id = None
        self._data = {}
        self._baseline = {}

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

        self._baseline = dict(self._data)
        self._started = True

    @staticmethod
    def _is_valid_id(session_id: str) -> bool:
        return (
            isinstance(session_id, str)
            and re.fullmatch(r"[a-f0-9]{40}", session_id) is not None
        )

    def _file_path(self, session_id: str) -> Path:
        return self.storage_path / f"{session_id}.json"

    def _revocation_path(self, session_id: str) -> Path:
        return self.storage_path / f".{session_id}.revoked"

    def _is_revoked_file(self, session_id: str) -> bool:
        return self._revocation_path(session_id).exists()

    def _revoke_file(self, session_id: str) -> None:
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self._file_path(session_id).unlink(missing_ok=True)
        self._revocation_path(session_id).write_text(
            str(int(time.time())),
            encoding="utf-8",
        )

    def _rotate_after_revoke(self) -> None:
        self.id = secrets.token_hex(20)
        self._data = {
            "_token": secrets.token_urlsafe(32),
        }
        self._baseline = dict(self._data)

    def _read(self, session_id: str) -> dict | None:
        if self.driver == "database":
            return self._read_from_database(session_id)
        return self._read_from_disk(session_id)

    def _read_from_disk(self, session_id: str) -> dict | None:
        if self._is_revoked_file(session_id):
            return None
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
        try:
            existing_payload = json.loads(row["payload"])
        except (json.JSONDecodeError, TypeError):
            existing_payload = None
        if isinstance(existing_payload, dict) and existing_payload.get("_revoked") is True:
            return None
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
        modified = {
            key: value
            for key, value in self._data.items()
            if key not in self._baseline or self._baseline[key] != value
        }
        deleted = [
            key
            for key in self._baseline
            if key not in self._data
        ]

        if self.driver == "database":
            self._merge_and_write_database(modified, deleted)
        else:
            self._merge_and_write_disk(modified, deleted)

    def invalidate(self) -> None:
        if not self._started:
            return
        old_id = self.id
        if old_id:
            if self.driver == "database":
                self._revoke_database(old_id)
            else:
                self._revoke_file(old_id)
        self._data = {"_token": secrets.token_urlsafe(32)}
        self._baseline = dict(self._data)
        self.id = secrets.token_hex(20)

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

    def _merge_and_write_disk(self, modified: dict, deleted: list[str]) -> None:
        lock_key = f"file:{self.storage_path}:{self.id}"
        with _get_session_lock(lock_key):
            lock_path = self.storage_path / f".{self.id}.lock"
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            with lock_path.open("a+b") as lock_file:
                if hasattr(__import__("os"), "name") and __import__("os").name == "nt":
                    import msvcrt
                    if lock_file.tell() == 0:
                        lock_file.write(b"\0")
                        lock_file.flush()
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    if self._is_revoked_file(self.id):
                        self._rotate_after_revoke()
                        self._write_to_disk()
                        return
                    latest = self._read_from_disk(self.id)
                    if latest is None:
                        latest = {}
                    merged = dict(self._baseline if not latest else latest)
                    for key in deleted:
                        merged.pop(key, None)
                    merged.update(modified)
                    self._data = merged
                    self._baseline = dict(merged)
                    self._write_to_disk()
                finally:
                    if __import__("os").name == "nt":
                        lock_file.seek(0)
                        msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)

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

    def _revoke_database(self, session_id: str) -> None:
        payload = json.dumps({"_revoked": True}, ensure_ascii=False)
        now = int(time.time())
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
        self.connection.statement(sql, [session_id, payload, now])

    def _merge_and_write_database(self, modified: dict, deleted: list[str]) -> None:
        if not hasattr(self.connection, "select"):
            self._write_to_database()
            return

        lock_key = f"database:{self.table}:{self.id}:{id(self.connection)}"
        with _get_session_lock(lock_key):
            for _ in range(3):
                rows = self.connection.select(
                    f"SELECT payload, last_activity FROM {self.table} WHERE session_id = ?",
                    [self.id],
                )
                latest = {}
                last_activity = None
                if rows:
                    try:
                        latest = json.loads(rows[0]["payload"])
                        if not isinstance(latest, dict):
                            latest = {}
                    except (json.JSONDecodeError, TypeError, KeyError):
                        latest = {}
                    last_activity = rows[0].get("last_activity")

                if latest.get("_revoked") is True:
                    self._rotate_after_revoke()
                    self._write_to_database()
                    return

                merged = dict(self._baseline if not latest else latest)
                for key in deleted:
                    merged.pop(key, None)
                merged.update(modified)
                now = int(time.time())
                payload = json.dumps(merged, ensure_ascii=False)

                if last_activity is None:
                    driver_name = self.connection.driver_name
                    if driver_name == "mysql":
                        affected = self.connection.statement(
                            (
                                f"INSERT INTO {self.table} "
                                "(session_id, payload, last_activity) "
                                "VALUES (?, ?, ?) "
                                "ON DUPLICATE KEY UPDATE session_id = session_id"
                            ),
                            [self.id, payload, now],
                        )
                    else:
                        affected = self.connection.statement(
                            (
                                f"INSERT INTO {self.table} "
                                "(session_id, payload, last_activity) VALUES (?, ?, ?) "
                                "ON CONFLICT (session_id) DO NOTHING"
                            ),
                            [self.id, payload, now],
                        )
                    if affected and affected > 0:
                        self._data = merged
                        self._baseline = dict(merged)
                        return
                    continue

                affected = self.connection.statement(
                    (
                        f"UPDATE {self.table} SET payload = ?, last_activity = ? "
                        "WHERE session_id = ? AND last_activity = ?"
                    ),
                    [payload, now, self.id, last_activity],
                )
                if affected and affected > 0:
                    self._data = merged
                    self._baseline = dict(merged)
                    return
            self._write_to_database()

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
        for path in self.storage_path.glob("*.revoked"):
            try:
                if path.stat().st_mtime <= cutoff:
                    path.unlink()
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
