# pyvlara-framework/src/pyvlara/Testing/TestResponse.py
import json
from typing import Any


class TestResponse:
    """Fluent assertion wrapper for in-memory HTTP responses."""

    def __init__(self, status_code: int, headers: list[tuple[str, str]], body: bytes):
        self.status_code = status_code
        self.headers = {k.lower(): v for k, v in headers}
        self.raw_body = body
        self.text = body.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.text)

    # -------------------------------------------------------------------------
    # Status Assertions
    # -------------------------------------------------------------------------

    def assert_status(self, expected: int) -> "TestResponse":
        assert self.status_code == expected, (
            f"Expected status code {expected}, received {self.status_code}.\n"
            f"Response body: {self.text[:500]}"
        )
        return self

    def assert_ok(self) -> "TestResponse":
        return self.assert_status(200)

    def assert_created(self) -> "TestResponse":
        return self.assert_status(201)

    def assert_no_content(self) -> "TestResponse":
        return self.assert_status(204)

    def assert_not_found(self) -> "TestResponse":
        return self.assert_status(404)

    def assert_unauthorized(self) -> "TestResponse":
        return self.assert_status(401)

    def assert_forbidden(self) -> "TestResponse":
        return self.assert_status(403)

    def assert_redirect(self, uri: str | None = None) -> "TestResponse":
        assert self.status_code in (301, 302, 303, 307, 308), (
            f"Expected a redirect status code (3xx), received {self.status_code}."
        )
        if uri is not None:
            location = self.headers.get("location", "")
            assert location == uri or location.endswith(uri), (
                f"Expected redirect to [{uri}], received [{location}]."
            )
        return self

    # -------------------------------------------------------------------------
    # Content & Header Assertions
    # -------------------------------------------------------------------------

    def assert_see(self, substring: str) -> "TestResponse":
        assert substring in self.text, (
            f"Expected response to contain [{substring}], but it was not found.\n"
            f"Response body: {self.text[:500]}"
        )
        return self

    def assert_dont_see(self, substring: str) -> "TestResponse":
        assert substring not in self.text, (
            f"Expected response NOT to contain [{substring}], but it was found."
        )
        return self

    def assert_header(self, name: str, value: str | None = None) -> "TestResponse":
        key = name.lower()
        assert key in self.headers, f"Header [{name}] is missing from the response."
        if value is not None:
            assert self.headers[key] == value, (
                f"Expected header [{name}] to be [{value}], received [{self.headers[key]}]."
            )
        return self

    def assert_json(self, expected: dict | list) -> "TestResponse":
        actual = self.json()
        if isinstance(expected, dict) and isinstance(actual, dict):
            for k, v in expected.items():
                assert k in actual, f"JSON key [{k}] missing from response: {actual}"
                assert actual[k] == v, (
                    f"JSON key [{k}] expected [{v!r}], received [{actual[k]!r}]."
                )
        else:
            assert actual == expected, (
                f"Expected JSON {expected!r}, received {actual!r}."
            )
        return self

    def assert_json_path(self, path: str, expected: Any) -> "TestResponse":
        data = self.json()
        for segment in path.split("."):
            if isinstance(data, dict):
                assert segment in data, f"JSON path [{path}] not found."
                data = data[segment]
            elif isinstance(data, list):
                idx = int(segment)
                data = data[idx]
            else:
                raise AssertionError(f"Cannot traverse [{segment}] in JSON path [{path}].")
        assert data == expected, (
            f"JSON path [{path}] expected [{expected!r}], received [{data!r}]."
        )
        return self