# pylara-framework/src/pylara/Http/Request.py
import json
from urllib.parse import parse_qs


class Request:
    _current: "Request | None" = None
    def __init__(self, environ: dict):
        Request._current = self
        self.environ = environ
        self.method = environ.get("REQUEST_METHOD", "GET").upper()
        self.path = environ.get("PATH_INFO", "/")
        self.query = {
            k: v[0] for k, v in parse_qs(environ.get("QUERY_STRING", "")).items()
        }
        self.headers = self._parse_headers(environ)
        self._body = self._parse_body(environ)

    def _parse_headers(self, environ: dict) -> dict:
        headers = {}
        for k, v in environ.items():
            if k.startswith("HTTP_"):
                headers[k[5:].replace("_", "-").title()] = v
        return headers

    def _parse_body(self, environ: dict) -> dict:
        try:
            length = int(environ.get("CONTENT_LENGTH", 0))
            raw = environ["wsgi.input"].read(length).decode("utf-8")
            return json.loads(raw) if raw else {}
        except (ValueError, json.JSONDecodeError):
            return {}

    def input(self, key: str, default=None):
        return self._body.get(key, self.query.get(key, default))

    def all(self) -> dict:
        return {**self.query, **self._body}

    def header(self, key: str, default=None):
        return self.headers.get(key.title(), default)