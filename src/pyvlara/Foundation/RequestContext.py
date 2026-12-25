from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import Iterator

_request_context: ContextVar[dict | None] = ContextVar(
    "pyvlara_request_context",
    default=None,
)


def set_request_context(
    application,
    request=None,
    session=None,
    auth_manager=None,
) -> Token:
    return _request_context.set({
        "application": application,
        "request": request,
        "session": session,
        "auth_manager": auth_manager,
    })


def reset_request_context(token: Token) -> None:
    _request_context.reset(token)


def _get_context_value(application, key):
    context = _request_context.get()
    if context is None or context["application"] is not application:
        return None
    return context.get(key)


def get_current_request(application):
    return _get_context_value(application, "request")


def get_current_session(application):
    return _get_context_value(application, "session")


def get_current_auth_manager(application):
    return _get_context_value(application, "auth_manager")


def set_current_auth_manager(application, auth_manager) -> None:
    context = _request_context.get()
    if context is None or context["application"] is not application:
        raise RuntimeError("AuthManager can only be created within its application request context.")
    updated = dict(context)
    updated["auth_manager"] = auth_manager
    _request_context.set(updated)


@contextmanager
def request_context(
    application,
    request,
    session,
    auth_manager=None,
) -> Iterator[None]:
    token = set_request_context(application, request, session, auth_manager)
    try:
        yield
    finally:
        reset_request_context(token)
