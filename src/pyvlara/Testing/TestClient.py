# pyvlara-framework/src/pyvlara/Testing/TestClient.py
import io
import json
from urllib.parse import urlencode, urlparse
from pyvlara.Testing.TestResponse import TestResponse


class TestClient:
    """In-memory WSGI test client for PyVLara applications."""

    def __init__(self, app):
        self.app = app

    def request(
        self,
        method: str,
        path: str,
        data: dict | str | bytes | None = None,
        json_data: dict | list | None = None,
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ) -> TestResponse:
        parsed = urlparse(path)
        query_string = parsed.query
        if query:
            extra = urlencode(query, doseq=True)
            query_string = f"{query_string}&{extra}" if query_string else extra

        req_headers = dict(headers or {})
        body_bytes = b""

        if json_data is not None:
            body_bytes = json.dumps(json_data).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        elif isinstance(data, dict):
            body_bytes = urlencode(data, doseq=True).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        elif isinstance(data, str):
            body_bytes = data.encode("utf-8")
        elif isinstance(data, bytes):
            body_bytes = data

        environ = {
            "REQUEST_METHOD": method.upper(),
            "PATH_INFO": parsed.path or "/",
            "QUERY_STRING": query_string,
            "SERVER_NAME": "localhost",
            "SERVER_PORT": "80",
            "SERVER_PROTOCOL": "HTTP/1.1",
            "wsgi.version": (1, 0),
            "wsgi.url_scheme": "http",
            "wsgi.input": io.BytesIO(body_bytes),
            "wsgi.errors": io.StringIO(),
            "wsgi.multithread": False,
            "wsgi.multiprocess": False,
            "wsgi.run_once": False,
            "CONTENT_LENGTH": str(len(body_bytes)),
        }

        for k, v in req_headers.items():
            upper = k.upper().replace("-", "_")
            if upper == "CONTENT_TYPE":
                environ["CONTENT_TYPE"] = v
            elif upper == "CONTENT_LENGTH":
                environ["CONTENT_LENGTH"] = v
            else:
                environ[f"HTTP_{upper}"] = v

        captured_status = {"code": 500}
        captured_headers: list[tuple[str, str]] = []

        def start_response(status: str, response_headers: list[tuple[str, str]], exc_info=None):
            captured_status["code"] = int(status.split(" ", 1)[0])
            captured_headers.extend(response_headers)

        chunks = self.app(environ, start_response)
        response_body = b"".join(
            chunk if isinstance(chunk, (bytes, bytearray)) else str(chunk).encode("utf-8")
            for chunk in chunks
        )
        return TestResponse(captured_status["code"], captured_headers, response_body)

    def get(self, path: str, headers: dict | None = None, query: dict | None = None) -> TestResponse:
        return self.request("GET", path, headers=headers, query=query)

    def post(self, path: str, data=None, json=None, headers: dict | None = None) -> TestResponse:
        return self.request("POST", path, data=data, json_data=json, headers=headers)

    def put(self, path: str, data=None, json=None, headers: dict | None = None) -> TestResponse:
        return self.request("PUT", path, data=data, json_data=json, headers=headers)

    def patch(self, path: str, data=None, json=None, headers: dict | None = None) -> TestResponse:
        return self.request("PATCH", path, data=data, json_data=json, headers=headers)

    def delete(self, path: str, headers: dict | None = None) -> TestResponse:
        return self.request("DELETE", path, headers=headers)