# pyvlara-framework/src/pyvlara/Foundation/Application.py
import importlib.util
import inspect
import mimetypes
from pathlib import Path
from pyvlara.Http.Request import Request
from pyvlara.Http.Response import Response
from pyvlara.Routing.Router import Router
from pyvlara.Support.Env import Env
from pyvlara.Support.Config import Config
from pyvlara.Support.helpers import set_current_app
from pyvlara.View.ViewEngine import ViewEngine
from pyvlara.Database.Connection import Connection
from pyvlara.Validation.FormRequest import FormRequest
from pyvlara.Auth.AuthManager import AuthManager
from pyvlara.Exceptions.ExceptionHandler import ExceptionHandler
from pyvlara.Log.Logger import Logger
from pyvlara.Events.Dispatcher import Dispatcher
from pyvlara.Queue.QueueManager import QueueManager


class ApplicationBuilder:
    def __init__(self, app: "Application"):
        self.app = app
        self._routing = {}

    def with_routing(self, web=None, api=None, commands=None, health=None):
        self._routing = {
            "web": web,
            "api": api,
            "commands": commands,
            "health": health,
        }
        return self

    def with_middleware(self, callback):
        callback(MiddlewareConfig(self.app))
        return self

    def with_exceptions(self, callback):
        callback(self.app)
        return self

    def create(self) -> "Application":
        app_tokens = set_current_app(self.app)
        try:
            # 1. Load .env and config/ files before loading routes
            self.app.bootstrap_configuration()

            # 2. Initialize Logging, Database, Cache, Queue, Storage, Views, Mail, and Auth
            self.app.bootstrap_logging()
            self.app.bootstrap_events()
            self.app.bootstrap_database()
            self.app.bootstrap_cache()
            self.app.bootstrap_queue()
            self.app.bootstrap_storage()
            self.app.bootstrap_views()
            self.app.bootstrap_mail()
            self.app.bootstrap_concurrency()
            self.app.bootstrap_auth()

            # 3. Register routes
            router = self.app.make(Router)

            if self._routing.get("health"):
                router.get(self._routing["health"], lambda: {"status": "ok"})

            if self._routing.get("web"):
                self._load_routes_file(Path(self._routing["web"]), router)

            if self._routing.get("api"):
                router.group("/api", lambda r: self._load_routes_file(Path(self._routing["api"]), r))

            return self.app
        finally:
            from pyvlara.Support.helpers import reset_current_app
            reset_current_app(app_tokens)

    def _load_routes_file(self, path: Path, router: Router):
        if not path.exists() or path.stat().st_size == 0:
            return
        spec = importlib.util.spec_from_file_location(path.stem, str(path))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if hasattr(module, "register"):
            module.register(router)


class Application:
    def __init__(self, base_path: Path):
        self._base_path = Path(base_path).resolve()
        self._bindings = {}
        self._singletons = {}

        set_current_app(self, only_if_unset=True)
        self.singleton(Application, lambda app: app)
        self.singleton(ExceptionHandler, lambda app: ExceptionHandler(app))

        config_repo = Config()
        self.singleton(Config, lambda app: config_repo)

        router = Router(self)
        self.singleton(Router, lambda app: router)

    def bootstrap_configuration(self) -> None:
        """Load environment variables from .env and load all config/*.py files."""
        Env.load(self.base_path(".env"), app=self)
        Env.activate(self)
        config_repo = self.make(Config)
        config_repo.load_directory(self.base_path("config"))

    @classmethod
    def configure(cls, base_path: Path) -> ApplicationBuilder:
        return ApplicationBuilder(cls(base_path))

    def base_path(self, sub: str = "") -> Path:
        return self._base_path / sub if sub else self._base_path

    def bind(self, abstract, concrete=None):
        self._singletons.pop(abstract, None)
        self._bindings[abstract] = {"concrete": concrete or abstract, "shared": False}

    def singleton(self, abstract, concrete=None):
        self._singletons.pop(abstract, None)
        self._bindings[abstract] = {"concrete": concrete or abstract, "shared": True}

    def instance(self, abstract, instance):
        """Register an existing object instance as a shared singleton in the container."""
        self._bindings[abstract] = {"concrete": lambda _app: instance, "shared": True}
        self._singletons[abstract] = instance
        return instance

    def make(self, abstract):
        from pyvlara.Foundation.RequestContext import (
            get_current_request,
            get_current_session,
            get_current_auth_manager,
            set_current_auth_manager,
        )
        from pyvlara.Session.SessionManager import SessionManager

        if abstract is Request:
            request = get_current_request(self)
            if request is not None:
                return request
        if abstract is SessionManager:
            session = get_current_session(self)
            if session is not None:
                return session
        if abstract is AuthManager:
            auth_manager = get_current_auth_manager(self)
            if auth_manager is not None:
                return auth_manager
            auth_manager = AuthManager(self)
            set_current_auth_manager(self, auth_manager)
            return auth_manager

        if abstract in self._singletons:
            return self._singletons[abstract]

        entry = self._bindings.get(abstract)
        concrete = entry["concrete"] if entry else abstract

        if callable(concrete) and not inspect.isclass(concrete):
            instance = concrete(self)
        elif inspect.isclass(concrete):
            instance = self._build(concrete)
        else:
            instance = concrete

        if entry and entry["shared"]:
            self._singletons[abstract] = instance

        return instance

    def _build(self, cls):
        sig = inspect.signature(cls.__init__)
        kwargs = {}
        for name, param in sig.parameters.items():
            if name == "self":
                continue
            if (
                param.annotation is not inspect.Parameter.empty
                and inspect.isclass(param.annotation)
                and param.annotation
                not in (str, int, float, bool, bytes, dict, list, set, tuple)
            ):
                kwargs[name] = self.make(param.annotation)
        return cls(**kwargs)

    def call(self, func, extra_params: dict = None):
        extra_params = extra_params or {}
        sig = inspect.signature(func)
        kwargs = {}
        for name, param in sig.parameters.items():
            if name == "self":
                continue
            if name in extra_params:
                kwargs[name] = extra_params[name]
            elif (
                inspect.isclass(param.annotation)
                and issubclass(param.annotation, FormRequest)
            ):
                base_req = self.make(Request)
                form_req = param.annotation(base_req)
                form_req.validate_resolved()
                kwargs[name] = form_req
            elif param.annotation is not inspect.Parameter.empty:
                kwargs[name] = self.make(param.annotation)
        return func(**kwargs)

    def bootstrap_logging(self) -> None:
        config_repo = self.make(Config)
        env_name = str(config_repo.get("app.env", "local"))
        logger = Logger(self.base_path("storage/logs/pyvlara.log"), env_name=env_name)
        self.singleton(Logger, lambda app: logger)

    def bootstrap_events(self) -> None:
        """Register the Event Dispatcher singleton."""
        dispatcher = Dispatcher(self)
        self.singleton(Dispatcher, lambda app: dispatcher)

    def bootstrap_storage(self) -> None:
        from pyvlara.Filesystem.StorageManager import StorageManager

        mgr = StorageManager(self.base_path("storage/app"))
        self.singleton(StorageManager, lambda app: mgr)

    def bootstrap_auth(self) -> None:
        from pyvlara.Auth.Access.Gate import Gate

        auth_manager = AuthManager(self)
        auth_manager.validate_configuration()
        self.singleton(AuthManager, lambda app: auth_manager)
        gate = Gate(self)
        self.singleton(Gate, lambda app: gate)

    def handle_request(self, request: Request):
        from pyvlara.Session.SessionManager import SessionManager
        from pyvlara.Support.Facades.Storage import Storage
        from pyvlara.Foundation.RequestContext import set_request_context, reset_request_context
        from pyvlara.Support.helpers import set_current_app, reset_current_app

        session = self.make_session_manager()
        app_token = set_current_app(self)
        request_token = set_request_context(self, request, session)
        try:
            # Serve public uploaded files at /storage/<path>
            if request.method == "GET" and request.path.startswith("/storage/"):
                rel_path = request.path[len("/storage/"):]
                if rel_path and Storage.exists(rel_path, disk="public"):
                    file_bytes = Storage.get(rel_path, binary=True, disk="public")
                    mime, _ = mimetypes.guess_type(rel_path)
                    return Response(
                        file_bytes,
                        status=200,
                        headers={"Content-Type": mime or "application/octet-stream"},
                    )

            router = self.make(Router)
            try:
                return router.dispatch(request)
            except Exception as exc:
                handler = self.make(ExceptionHandler)
                handler.report(exc)
                return handler.render(request, exc)
        finally:
            reset_request_context(request_token)
            reset_current_app(app_token)

    def make_session_manager(self):
        from pyvlara.Session.SessionManager import SessionManager

        config = self.make(Config)
        return SessionManager(
            storage_path=self.base_path("storage/framework/sessions"),
            driver=str(config.get("session.driver", "file")).lower(),
            lifetime_minutes=config.get("session.lifetime", 120),
            connection=self.make(Connection),
            table=config.get("session.table", "sessions"),
        )

    def __call__(self, environ, start_response):
        request = Request(environ)
        response = self.handle_request(request)
        return response(environ, start_response)

    def bootstrap_views(self) -> None:
        """Register the Jinja2-backed ViewEngine pointing to resources/views."""
        config_repo = self.make(Config)
        debug = bool(config_repo.get("app.debug", True))
        engine = ViewEngine(
            views_path=self.base_path("resources/views"),
            cache_path=self.base_path("storage/framework/views"),
            debug=debug,
        )
        self.singleton(ViewEngine, lambda app: engine)

    def bootstrap_database(self) -> None:
        """Bind the default database Connection singleton from config/database.py."""
        config_repo = self.make(Config)
        default_conn = config_repo.get("database.default", "sqlite")
        raw_conn_config = config_repo.get(f"database.connections.{default_conn}")

        if isinstance(raw_conn_config, dict):
            conn_config = dict(raw_conn_config)
        else:
            conn_config = {
                "driver": "sqlite",
                "database": str(self.base_path("database/database.sqlite")),
            }

        driver_name = str(conn_config.get("driver", default_conn)).lower()
        conn_config.setdefault("driver", driver_name)

        if driver_name == "sqlite":
            db_file = str(
                conn_config.get("database") or self.base_path("database/database.sqlite")
            )
            if db_file != ":memory:" and not db_file.startswith("file:"):
                db_path = Path(db_file)
                if not db_path.is_absolute():
                    db_path = self.base_path(str(db_path))
                conn_config["database"] = str(db_path)

        conn = Connection(conn_config)
        self.singleton(Connection, lambda app: conn)

    def bootstrap_cache(self) -> None:
        """Register the cache manager after configuration and database setup."""
        from pyvlara.Cache.CacheManager import CacheManager

        manager = CacheManager(self)
        self.singleton(CacheManager, lambda app: manager)

    def bootstrap_queue(self) -> None:
        """Register the QueueManager singleton."""
        mgr = QueueManager(self)
        self.singleton(QueueManager, lambda app: mgr)

    def bootstrap_mail(self) -> None:
        """Register the Mailer singleton from config/mail.py."""
        from pyvlara.Mail.Mailer import Mailer

        config_repo = self.make(Config)
        mail_config = dict(config_repo.get("mail", {}) or {})
        mailer = Mailer(app=self, config=mail_config)
        self.singleton(Mailer, lambda app: mailer)

    def bootstrap_concurrency(self) -> None:
        """Register the ConcurrencyManager singleton from config/concurrency.py."""
        from pyvlara.Concurrency.ConcurrencyManager import ConcurrencyManager

        config_repo = self.make(Config)
        concurrency_config = dict(config_repo.get("concurrency", {}) or {})
        mgr = ConcurrencyManager(app=self, config=concurrency_config)
        self.singleton(ConcurrencyManager, lambda app: mgr)

class MiddlewareConfig:
    def __init__(self, app: "Application"):
        self.app = app

    def alias(self, aliases: dict[str, type]) -> None:
        self.app.make(Router).alias_middleware(aliases)