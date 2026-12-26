import base64
import fnmatch
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable
from pyvlara.Http.Client.ClientResponse import ClientResponse
from pyvlara.Http.Client.Exceptions import ConnectionException


class PendingRequest:
    """Fluent builder for outbound HTTP requests."""

    def __init__(self, factory: "HttpFactory"):
        self._factory = factory
        self._base_url: str = ""
        self._headers: dict[str, str] = {}
        self._timeout: float = 30.0
        self._as_form: bool = False
        self._retries: int = 0
        self._retry_delay_ms: int = 0

    def base_url(self, url: str) -> "PendingRequest":
        self._base_url = url.rstrip("/")
        return self

    def with_headers(self, headers: dict[str, str]) -> "PendingRequest":
        self._headers.update(headers)
        return self

    def with_token(self, token: str, token_type: str = "Bearer") -> "PendingRequest":
        self._headers["Authorization"] = f"{token_type} {token}"
        return self

    def with_basic_auth(self, username: str, password: str) -> "PendingRequest":
        creds = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        self._headers["Authorization"] = f"Basic {creds}"
        return self

    def accept_json(self) -> "PendingRequest":
        self._headers["Accept"] = "application/json"
        return self

    def as_form(self) -> "PendingRequest":
        self._as_form = True
        return self

    def timeout(self, seconds: float) -> "PendingRequest":
        self._timeout = float(seconds)
        return self

    def retry(self, times: int, sleep_ms: int = 0) -> "PendingRequest":
        self._retries = max(0, int(times))
        self._retry_delay_ms = max(0, int(sleep_ms))
        return self

    def get(self, url: str, params: dict[str, Any] | None = None) -> ClientResponse:
        return self.send("GET", url, params=params)

    def head(self, url: str, params: dict[str, Any] | None = None) -> ClientResponse:
        return self.send("HEAD", url, params=params)

    def post(self, url: str, data: dict | list | None = None) -> ClientResponse:
        return self.send("POST", url, data=data)

    def put(self, url: str, data: dict | list | None = None) -> ClientResponse:
        return self.send("PUT", url, data=data)

    def patch(self, url: str, data: dict | list | None = None) -> ClientResponse:
        return self.send("PATCH", url, data=data)

    def delete(self, url: str, data: dict | list | None = None) -> ClientResponse:
        return self.send("DELETE", url, data=data)

    def send(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        data: dict | list | None = None,
    ) -> ClientResponse:
        full_url = f"{self._base_url}/{url.lstrip('/')}" if self._base_url and not url.startswith(("http://", "https://")) else url
        if params:
            sep = "&" if "?" in full_url else "?"
            full_url = f"{full_url}{sep}{urllib.parse.urlencode(params)}"

        headers = dict(self._headers)
        body_bytes: bytes | None = None
        if data is not None:
            if self._as_form and isinstance(data, dict):
                body_bytes = urllib.parse.urlencode(data).encode("utf-8")
                headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
            else:
                body_bytes = json.dumps(data).encode("utf-8")
                headers.setdefault("Content-Type", "application/json")

        self._factory._recorded.append({
            "method": method.upper(),
            "url": full_url,
            "headers": headers,
            "data": data,
        })

        fake_resp = self._factory._match_fake(method.upper(), full_url, data, headers)
        if fake_resp is not None:
            return fake_resp

        attempts = self._retries + 1
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                req = urllib.request.Request(full_url, data=body_bytes, headers=headers, method=method.upper())
                with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                    return ClientResponse(resp.status, resp.read(), dict(resp.headers))
            except urllib.error.HTTPError as err:
                resp = ClientResponse(err.code, err.read(), dict(err.headers or {}))
                if attempt + 1 < attempts and resp.server_error():
                    if self._retry_delay_ms:
                        time.sleep(self._retry_delay_ms / 1000.0)
                    continue
                return resp
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_exc = exc
                if attempt + 1 < attempts:
                    if self._retry_delay_ms:
                        time.sleep(self._retry_delay_ms / 1000.0)
                    continue
                raise ConnectionException(f"Connection failed for [{full_url}]: {exc}") from exc

        raise ConnectionException(str(last_exc))


class HttpFactory:
    """Factory creating outbound HTTP requests and managing test fakes."""

    def __init__(self):
        self._fakes: list[tuple[str, Any]] = []
        self._recorded: list[dict[str, Any]] = []

    def response(
        self,
        body: dict | list | str | bytes = "",
        status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> ClientResponse:
        hdrs = dict(headers or {})
        if isinstance(body, (dict, list)):
            raw = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        else:
            raw = body
        return ClientResponse(status, raw, hdrs)

    def fake(self, stubs: dict[str, Any] | Callable | None = None) -> "HttpFactory":
        self._fakes = []
        self._recorded = []
        if stubs is None:
            self._fakes.append(("*", self.response("", 200)))
        elif callable(stubs):
            self._fakes.append(("*", stubs))
        else:
            for pattern, handler in stubs.items():
                self._fakes.append((pattern, handler))
        return self

    def clear_fakes(self) -> None:
        self._fakes = []
        self._recorded = []

    def recorded(self) -> list[dict[str, Any]]:
        return list(self._recorded)

    def assert_sent(self, callback: Callable[[dict[str, Any]], bool]) -> None:
        if not any(callback(req) for req in self._recorded):
            raise AssertionError("An expected HTTP request was not sent.")

    def _match_fake(self, method: str, url: str, data: Any, headers: dict[str, str]) -> ClientResponse | None:
        for pattern, handler in self._fakes:
            if pattern == "*" or fnmatch.fnmatch(url, pattern) or url == pattern:
                if callable(handler):
                    return handler({"method": method, "url": url, "data": data, "headers": headers})
                return handler
        return None

    def new_request(self) -> PendingRequest:
        return PendingRequest(self)

    def __getattr__(self, name: str):
        return getattr(self.new_request(), name)
