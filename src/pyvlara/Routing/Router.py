# pyvlara-framework/src/pyvlara/Routing/Router.py
import re
from pyvlara.Http.Pipeline import Pipeline
from pyvlara.Http.Response import Response
from pyvlara.Validation.FormRequest import AuthorizationException
from pyvlara.Validation.Validator import ValidationException


class RouteItem:
    def __init__(self, method: str, uri: str, action, router: "Router" = None):
        self.method = method
        self.uri = uri if uri.startswith("/") else f"/{uri}"
        self.action = action
        self._router = router
        self._name: str | None = None
        self.middlewares = []
        self._compile_regex()

    def _compile_regex(self):
        pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", self.uri)
        self.regex = re.compile(f"^{pattern}$")

    def prefix(self, prefix: str) -> "RouteItem":
        clean_prefix = "/" + prefix.strip("/")
        self.uri = f"{clean_prefix}{self.uri}" if self.uri != "/" else clean_prefix
        self._compile_regex()
        return self

    def name(self, route_name: str) -> "RouteItem":
        """Assign a unique name to the route for URL generation."""
        self._name = route_name
        if self._router is not None:
            self._router.register_named_route(route_name, self)
        return self

    def middleware(self, *middlewares) -> "RouteItem":
        """Attach middleware classes or string aliases to the route."""
        for item in middlewares:
            if isinstance(item, (list, tuple)):
                self.middlewares.extend(item)
            else:
                self.middlewares.append(item)
        return self


class RouteGroup:
    """Fluent route group builder supporting prefix and middleware."""

    def __init__(self, router: "Router", prefix: str = "", middlewares: list = None):
        self.router = router
        self._prefix = prefix
        self._middlewares = middlewares or []

    def group(self, callback) -> None:
        self.router.group(
            prefix=self._prefix,
            callback=callback,
            middlewares=self._middlewares,
        )


class Router:
    def __init__(self, app):
        self.app = app
        self.routes: list[RouteItem] = []
        self.named_routes: dict[str, RouteItem] = {}
        self.middleware_aliases: dict[str, type] = {}
        self._current_prefix = ""
        self._current_middlewares: list = []

    def alias_middleware(self, aliases: dict[str, type]) -> None:
        """Register short string aliases for middleware classes."""
        self.middleware_aliases.update(aliases)

    def register_named_route(self, name: str, route: RouteItem) -> None:
        self.named_routes[name] = route

    def get(self, uri: str, action) -> RouteItem:
        return self._add("GET", uri, action)

    def post(self, uri: str, action) -> RouteItem:
        return self._add("POST", uri, action)

    def put(self, uri: str, action) -> RouteItem:
        return self._add("PUT", uri, action)

    def patch(self, uri: str, action) -> RouteItem:
        return self._add("PATCH", uri, action)

    def delete(self, uri: str, action) -> RouteItem:
        return self._add("DELETE", uri, action)

    def resource(self, name: str, controller_cls) -> list[RouteItem]:
        """Register standard RESTful resource routes like Laravel's Route::resource()."""
        base = name.strip("/")
        singular = base[:-1] if base.endswith("s") else base
        param = f"{{{singular}}}"

        specs = [
            ("GET", f"/{base}", "index", f"{base}.index"),
            ("GET", f"/{base}/create", "create", f"{base}.create"),
            ("POST", f"/{base}", "store", f"{base}.store"),
            ("GET", f"/{base}/{param}", "show", f"{base}.show"),
            ("GET", f"/{base}/{param}/edit", "edit", f"{base}.edit"),
            ("PUT", f"/{base}/{param}", "update", f"{base}.update"),
            ("DELETE", f"/{base}/{param}", "destroy", f"{base}.destroy"),
        ]

        created = []
        for method, uri, action_name, route_name in specs:
            if hasattr(controller_cls, action_name):
                item = self._add(method, uri, (controller_cls, action_name)).name(route_name)
                created.append(item)
        return created

    def middleware(self, *middlewares) -> RouteGroup:
        flat = []
        for item in middlewares:
            if isinstance(item, (list, tuple)):
                flat.extend(item)
            else:
                flat.append(item)
        return RouteGroup(self, middlewares=flat)

    def prefix(self, prefix: str) -> RouteGroup:
        return RouteGroup(self, prefix=prefix)

    def group(self, prefix: str = "", callback=None, middlewares: list = None):
        # Support backward-compatible positional call: router.group("/api", callback)
        if callable(prefix) and callback is None:
            callback = prefix
            prefix = ""

        prev_prefix = self._current_prefix
        prev_middlewares = list(self._current_middlewares)

        if prefix:
            self._current_prefix = f"{prev_prefix}/{prefix.strip('/')}".rstrip("/")
        if middlewares:
            self._current_middlewares.extend(middlewares)

        if callback:
            callback(self)

        self._current_prefix = prev_prefix
        self._current_middlewares = prev_middlewares

    def _add(self, method: str, uri: str, action) -> RouteItem:
        route = RouteItem(method, uri, action, router=self)
        if self._current_prefix:
            route.prefix(self._current_prefix)
        if self._current_middlewares:
            route.middleware(*self._current_middlewares)
        self.routes.append(route)
        return route

    def url(self, name: str, **params) -> str:
        """Generate a URL for a named route."""
        if name not in self.named_routes:
            raise KeyError(f"Route [{name}] is not defined.")
        uri = self.named_routes[name].uri
        for key, value in params.items():
            uri = uri.replace(f"{{{key}}}", str(value))
        return uri

    def _resolve_middlewares(self, items: list) -> list:
        resolved = []
        for item in items:
            if isinstance(item, str):
                if item not in self.middleware_aliases:
                    raise KeyError(f"Middleware alias [{item}] is not registered.")
                resolved.append(self.middleware_aliases[item])
            else:
                resolved.append(item)
        return resolved

    def _bind_request(self, request) -> None:
        """Bind the active request instance into the application container."""
        from pyvlara.Http.Request import Request

        if hasattr(self.app, "instance"):
            self.app.instance(Request, request)
            self.app.instance(type(request), request)
        else:
            if hasattr(self.app, "_instances"):
                self.app._instances[Request] = request
                self.app._instances[type(request)] = request
            self.app.singleton(Request, lambda _: request)

    def dispatch(self, request):
        self._bind_request(request)
        for route in self.routes:
            if route.method != request.method:
                continue
            match = route.regex.match(request.path)
            if match:
                params = match.groupdict()
                pipes = self._resolve_middlewares(route.middlewares)
                return (
                    Pipeline(self.app)
                    .send(request)
                    .through(pipes)
                    .then(lambda req: self._run_action(route.action, req, params))
                )
        return Response({"error": "Not Found"}, status=404)

    def _run_action(self, action, request, params):
        self._bind_request(request)

        if isinstance(action, (tuple, list)):
            controller_cls, method_name = action
            controller = self.app.make(controller_cls)
            if not hasattr(controller, method_name):
                return Response(
                    {
                        "error": "BadMethodCallException",
                        "message": f"Method [{controller_cls.__name__}::{method_name}] does not exist.",
                    },
                    status=500,
                )
            handler = getattr(controller, method_name)
        else:
            handler = action

        try:
            result = self.app.call(handler, params)
        except AuthorizationException as exc:
            return Response({"message": exc.message}, status=403)
        except ValidationException as exc:
            return self._handle_validation_exception(request, exc)

        return result if isinstance(result, Response) else Response(result)

    def _handle_validation_exception(self, request, exc: ValidationException) -> Response:
        """Return 422 JSON for API/JSON requests, or flash errors and redirect back for web forms."""
        is_json_req = (
            request.path.startswith("/api")
            or (hasattr(request, "wants_json") and request.wants_json())
            or (hasattr(request, "is_json") and request.is_json())
        )
        if is_json_req:
            return Response({"message": exc.message, "errors": exc.errors}, status=422)

        from pyvlara.Http.RedirectResponse import RedirectResponse
        from pyvlara.Session.SessionManager import SessionManager

        try:
            session_mgr = self.app.make(SessionManager)
            if getattr(session_mgr, "_started", False):
                session_mgr.flash("errors", exc.errors)
                excluded = {"_token", "password", "password_confirmation"}
                raw_input = {
                    **getattr(request, "query", {}),
                    **getattr(request, "_body", {}),
                }
                old_input = {k: v for k, v in raw_input.items() if k not in excluded}
                session_mgr.flash("_old_input", old_input)
        except Exception:
            pass

        referer = request.header("Referer") if hasattr(request, "header") else None
        return RedirectResponse(referer or "/")