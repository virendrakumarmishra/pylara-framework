# pylara-framework/src/pylara/Http/Response.py
import json

STATUS_TEXT = {
    200: "200 OK",
    201: "201 Created",
    204: "204 No Content",
    401: "401 Unauthorized",
    403: "403 Forbidden",
    404: "404 Not Found",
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
        self.headers = headers or {"Content-Type": "text/html; charset=utf-8"}

        if isinstance(content, (dict, list)) or hasattr(content, "to_dict"):
            self.content = json.dumps(content, default=_json_serializer)
            self.headers["Content-Type"] = "application/json"
        else:
            self.content = str(content)

    def __call__(self, environ, start_response):
        body = self.content.encode("utf-8")
        self.headers["Content-Length"] = str(len(body))
        status_str = STATUS_TEXT.get(self.status, f"{self.status} OK")
        start_response(status_str, list(self.headers.items()))
        return [body]