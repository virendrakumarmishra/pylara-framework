import json
import secrets
from pathlib import Path


class SessionManager:
    COOKIE_NAME = "pylara_session"

    def __init__(self, storage_path: Path):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.id: str | None = None
        self._data: dict = {}
        self._started = False

    def start(self, session_id: str | None = None) -> None:
        if session_id and self._is_valid_id(session_id):
            self.id = session_id
        else:
            self.id = secrets.token_hex(20)

        self._data = self._read_from_disk(self.id)

        # Ensure a CSRF token always exists in the session
        if "_token" not in self._data:
            self._data["_token"] = secrets.token_urlsafe(32)

        self._started = True

    def _is_valid_id(self, session_id: str) -> bool:
        return isinstance(session_id, str) and len(session_id) == 40 and session_id.isalnum()

    def _file_path(self, session_id: str) -> Path:
        return self.storage_path / f"{session_id}.json"

    def _read_from_disk(self, session_id: str) -> dict:
        path = self._file_path(session_id)
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def save(self) -> None:
        if not self._started or not self.id:
            return
        # Age flash data: move "_flash.new" to "_flash.old" and purge expired keys
        flash_meta = self._data.get("_flash", {"new": [], "old": []})
        for old_key in flash_meta.get("old", []):
            if old_key not in flash_meta.get("new", []):
                self._data.pop(old_key, None)

        self._data["_flash"] = {
            "old": list(flash_meta.get("new", [])),
            "new": [],
        }
        self._file_path(self.id).write_text(
            json.dumps(self._data, indent=2), encoding="utf-8"
        )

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