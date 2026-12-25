# pyvlara-framework/src/pyvlara/Http/Response.py
import json

STATUS_TEXT = {
    200: "200 OK",
    201: "201 Created",
    204: "204 No Content",
    302: "302 Found",
    401: "401 Unauthorized",
    403: "403 Forbidden",
    404: "404 Not Found",
    419: "419 Page Expired",
    422: "422 Unprocessable Entity",
    500: "500 Internal Server Error",
}


def _json_serializer(obj):
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


class Response:
    def __init__(self, content="", status: int = 200, headers: dict = None):
        self.status = status
        self.headers = dict(headers) if headers else {"Content-Type": "text/html; charset=utf-8"}
        self._cookies: list[str] = []

        if isinstance(content, (dict, list)) or hasattr(content, "to_dict"):
            self.content = json.dumps(content, default=_json_serializer)
            self.headers["Content-Type"] = "application/json"
        else:
            self.content = str(content)

    def set_cookie(
        self,
        name: str,
        value: str,
        path: str = "/",
        http_only: bool = True,
        same_site: str = "Lax",
        max_age: int | None = None,
    ) -> "Response":
        parts = [f"{name}={value}", f"Path={path}", f"SameSite={same_site}"]
        if max_age is not None:
            if isinstance(max_age, bool) or not isinstance(max_age, int) or max_age < 0:
                raise ValueError("Cookie max_age must be a non-negative integer.")
            parts.append(f"Max-Age={max_age}")
        if http_only:
            parts.append("HttpOnly")
        self._cookies.append("; ".join(parts))
        return self

    def __call__(self, environ, start_response):
        body = self.content.encode("utf-8")
        self.headers["Content-Length"] = str(len(body))
        status_str = STATUS_TEXT.get(self.status, f"{self.status} OK")

        header_list = list(self.headers.items())
        for cookie_str in self._cookies:
            header_list.append(("Set-Cookie", cookie_str))

        start_response(status_str, header_list)
        return [body]