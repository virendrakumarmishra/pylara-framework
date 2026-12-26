import json
from typing import Any
from pyvlara.Http.Client.Exceptions import RequestException


class ClientResponse:
    """Wrapper around an outbound HTTP response."""

    def __init__(
        self,
        status_code: int,
        body: bytes | str = b"",
        headers: dict[str, str] | None = None,
    ):
        self._status = int(status_code)
        self._raw = body.encode("utf-8") if isinstance(body, str) else bytes(body or b"")
        self._headers = {k: v for k, v in (headers or {}).items()}
        self._headers_lower = {k.lower(): v for k, v in self._headers.items()}
        self._json_cache = None
        self._json_loaded = False

    def status(self) -> int:
        return self._status

    def ok(self) -> bool:
        return self._status == 200

    def successful(self) -> bool:
        return 200 <= self._status < 300

    def redirect(self) -> bool:
        return 300 <= self._status < 400

    def client_error(self) -> bool:
        return 400 <= self._status < 500

    def server_error(self) -> bool:
        return 500 <= self._status < 600

    def failed(self) -> bool:
        return self.client_error() or self.server_error()

    def body(self) -> str:
        return self._raw.decode("utf-8", errors="replace")

    def bytes(self) -> bytes:
        return self._raw

    def json(self, key: str | None = None, default: Any = None) -> Any:
        if not self._json_loaded:
            self._json_loaded = True
            try:
                self._json_cache = json.loads(self.body()) if self._raw else None
            except json.JSONDecodeError:
                self._json_cache = None
        if key is None:
            return self._json_cache
        current = self._json_cache
        for part in key.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return default
        return current

    def header(self, name: str, default: str | None = None) -> str | None:
        return self._headers_lower.get(name.lower(), default)

    def headers(self) -> dict[str, str]:
        return dict(self._headers)

    def throw(self) -> "ClientResponse":
        if self.failed():
            raise RequestException(self)
        return self

    def __repr__(self) -> str:
        return f"<ClientResponse status={self._status}>"
