# pyvlara-framework/src/pyvlara/Support/helpers.py
from pathlib import Path
from contextvars import ContextVar
from pyvlara.Support.Env import Env
from pyvlara.Support.Config import Config
from pyvlara.Routing.Router import Router
from pyvlara.View.ViewEngine import ViewEngine

_current_app: ContextVar[object | None] = ContextVar(
    "pyvlara_current_application",
    default=None,
)


def set_current_app(application, only_if_unset: bool = False):
    """Bind the active Application instance for global helper access."""
    from pyvlara.Support.Env import Env

    if only_if_unset and _current_app.get() is not None:
        app_token = _current_app.set(_current_app.get())
        env_token = Env.activate(_current_app.get())
        return app_token, env_token
    app_token = _current_app.set(application)
    env_token = Env.activate(application)
    return app_token, env_token

def reset_current_app(tokens) -> None:
    from pyvlara.Support.Env import Env

    app_token, env_token = tokens
    Env.reset_active(env_token)
    _current_app.reset(app_token)


def app(abstract=None):
    """Resolve a service from the container or return the Application instance."""
    application = _current_app.get()
    if application is None:
        raise RuntimeError("Application has not been booted yet.")
    if abstract is None:
        return application
    return application.make(abstract)


def base_path(sub: str = "") -> Path:
    """Return the application root path or a subpath inside it."""
    return app().base_path(sub)


def env(key: str, default=None):
    """Get an environment variable value with automatic type casting."""
    return Env.get(key, default)


def config(key: str | dict = None, default=None):
    """Get or set configuration values using dot notation."""
    repo: Config = app(Config)
    if key is None:
        return repo
    if isinstance(key, dict):
        for k, v in key.items():
            repo.set(k, v)
        return None
    return repo.get(key, default)

def route(name: str, **params) -> str:
    """Generate the URL to a named route."""
    return app(Router).url(name, **params)

def view(template: str, data: dict = None, status: int = 200):
    """Render a view template from resources/views/ and return an HTTP Response."""
    return app(ViewEngine).render(template, data=data, status=status)

def session(key: str | None = None, default=None):
    from pyvlara.Session.SessionManager import SessionManager

    mgr = app(SessionManager)
    if key is None:
        return mgr
    return mgr.get(key, default)


def redirect(to: str, status: int = 302):
    from pyvlara.Http.Response import Response

    return Response("", status=status, headers={"Location": to})


def collect(items=None):
    """Create a new Collection instance from an iterable or dict."""
    from pyvlara.Support.Collection import Collection

    return Collection(items)