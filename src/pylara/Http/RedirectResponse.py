# pylara-framework/src/pylara/Http/RedirectResponse.py
from pylara.Http.Response import Response


class RedirectResponse(Response):
    """HTTP redirect response supporting direct URLs and named routes."""

    def __init__(self, url: str = "/", status: int = 302):
        super().__init__(content="", status=status, headers={"Location": url})

    def to(self, url: str) -> "RedirectResponse":
        self.headers["Location"] = url
        return self

    def route(self, name: str, **params) -> "RedirectResponse":
        from pylara.Support.helpers import route

        self.headers["Location"] = route(name, **params)
        return self


def redirect(url: str = None) -> RedirectResponse:
    """Create a redirect response or a redirector builder."""
    return RedirectResponse(url or "/")