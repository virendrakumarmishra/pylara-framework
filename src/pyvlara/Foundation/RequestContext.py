from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import Iterator


_current_request: ContextVar[object | None] = ContextVar(
    "pyvlara_current_request",
    default=None,
)
_current_session: ContextVar[object | None] = ContextVar(
    "pyvlara_current_session",
    default=None,
)
_current_auth_manager: ContextVar[object | None] = ContextVar(
    "pyvlara_current_auth_manager",
    default=None,
)


def set_request_context(request=None, session=None, auth_manager=None) -> tuple[Token, Token, Token]:
    return (
        _current_request.set(request),
        _current_session.set(session),
        _current_auth_manager.set(auth_manager),
    )


def reset_request_context(tokens: tuple[Token, Token, Token]) -> None:
    _current_auth_manager.reset(tokens[2])
    _current_session.reset(tokens[1])
    _current_request.reset(tokens[0])


def get_current_request():
    return _current_request.get()


def get_current_session():
    return _current_session.get()


def get_current_auth_manager():
    return _current_auth_manager.get()


def set_current_auth_manager(auth_manager) -> None:
    _current_auth_manager.set(auth_manager)


@contextmanager
def request_context(request, session, auth_manager=None) -> Iterator[None]:
    tokens = set_request_context(request, session, auth_manager)
    try:
        yield
    finally:
        reset_request_context(tokens)
