import json
from email.parser import BytesParser
from email.policy import default as email_default
from http.cookies import SimpleCookie
from urllib.parse import parse_qs
from pyvlara.Http.UploadedFile import UploadedFile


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
        self.cookies = self._parse_cookies(environ)
        self.files: dict[str, UploadedFile | list[UploadedFile]] = {}
        self._body = self._parse_body(environ)

    def _parse_headers(self, environ: dict) -> dict:
        headers = {}
        for k, v in environ.items():
            if k.startswith("HTTP_"):
                headers[k[5:].replace("_", "-").title()] = v
        if "CONTENT_TYPE" in environ:
            headers["Content-Type"] = environ["CONTENT_TYPE"]
        return headers

    def _parse_cookies(self, environ: dict) -> dict:
        raw_cookie = environ.get("HTTP_COOKIE", "")
        if not raw_cookie:
            return {}
        cookie = SimpleCookie()
        cookie.load(raw_cookie)
        return {k: morsel.value for k, morsel in cookie.items()}

    def _parse_body(self, environ: dict) -> dict:
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
            if length <= 0:
                return {}
            raw_bytes = environ["wsgi.input"].read(length)
            if not raw_bytes:
                return {}

            content_type = environ.get("CONTENT_TYPE", "")

            if "multipart/form-data" in content_type:
                return self._parse_multipart(raw_bytes, content_type)

            raw = raw_bytes.decode("utf-8")
            if "application/x-www-form-urlencoded" in content_type:
                return {k: v[0] if len(v) == 1 else v for k, v in parse_qs(raw).items()}

            return json.loads(raw)
        except (ValueError, json.JSONDecodeError):
            return {}

    def _parse_multipart(self, raw_bytes: bytes, content_type: str) -> dict:
        header_block = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
        msg = BytesParser(policy=email_default).parsebytes(header_block + raw_bytes)

        fields: dict = {}
        if not msg.is_multipart():
            return fields

        for part in msg.iter_parts():
            disposition = part.get("Content-Disposition", "")
            if "form-data" not in disposition:
                continue

            name = part.get_param("name", header="Content-Disposition")
            filename = part.get_param("filename", header="Content-Disposition")
            if not name:
                continue

            payload = part.get_payload(decode=True) or b""

            if filename is not None:
                if filename != "":
                    uploaded = UploadedFile(
                        filename=filename,
                        content=payload,
                        content_type=part.get_content_type(),
                    )
                    if name in self.files:
                        existing = self.files[name]
                        if isinstance(existing, list):
                            existing.append(uploaded)
                        else:
                            self.files[name] = [existing, uploaded]
                    else:
                        self.files[name] = uploaded
            else:
                text_val = payload.decode("utf-8", errors="replace")
                if name in fields:
                    existing_val = fields[name]
                    if isinstance(existing_val, list):
                        existing_val.append(text_val)
                    else:
                        fields[name] = [existing_val, text_val]
                else:
                    fields[name] = text_val

        return fields

    def file(self, key: str) -> UploadedFile | list[UploadedFile] | None:
        return self.files.get(key)

    def has_file(self, key: str) -> bool:
        item = self.files.get(key)
        if isinstance(item, list):
            return any(f.is_valid() for f in item)
        return item is not None and item.is_valid()

    def cookie(self, key: str, default=None):
        return self.cookies.get(key, default)

    def input(self, key: str, default=None):
        return self._body.get(key, self.query.get(key, default))

    def all(self) -> dict:
        return {**self.query, **self._body, **self.files}

    def only(self, *keys: str) -> dict:
        """Return a subset of input containing only the specified keys."""
        data = self.all()
        return {k: data[k] for k in keys if k in data}

    def except_(self, *keys: str) -> dict:
        """Return all input except the specified keys (e.g., request.except_('_token'))."""
        excluded = set(keys)
        return {k: v for k, v in self.all().items() if k not in excluded}

    def has(self, *keys: str) -> bool:
        """Determine if all given keys exist in the request input."""
        data = self.all()
        return all(k in data for k in keys)

    def filled(self, key: str) -> bool:
        """Determine if a key is present and not an empty string or None."""
        val = self.input(key)
        return val is not None and str(val).strip() != ""

    def is_json(self) -> bool:
        return "application/json" in self.headers.get("Content-Type", "")

    def wants_json(self) -> bool:
        return "application/json" in self.headers.get("Accept", "")

    def ip(self) -> str:
        forwarded = self.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return self.environ.get("REMOTE_ADDR", "127.0.0.1")

    def to_dict(self) -> dict:
        """Full diagnostic snapshot of the request (useful for debugging)."""
        return {
            "method": self.method,
            "path": self.path,
            "ip": self.ip(),
            "query": self.query,
            "body": self._body,
            "files": {
                k: [f.to_dict() for f in v] if isinstance(v, list) else v.to_dict()
                for k, v in self.files.items()
            },
            "all": self.all(),
            "headers": self.headers,
            "cookies": self.cookies,
        }

    def header(self, key: str, default=None):
        return self.headers.get(key.title(), default)