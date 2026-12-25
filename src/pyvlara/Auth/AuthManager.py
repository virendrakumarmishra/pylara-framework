# pyvlara-framework/src/pyvlara/Auth/AuthManager.py
from pyvlara.Auth.Guards.SessionGuard import SessionGuard
from pyvlara.Auth.Guards.TokenGuard import TokenGuard


class AuthManager:
    """Manages session ('web') and token ('api') authentication guards."""

    def __init__(self, app):
        self.app = app
        self._guards: dict = {}

    def validate_configuration(self) -> None:
        from pyvlara.Support.helpers import config

        guards = config("auth.guards", {})
        if guards is None:
            guards = {}
        if not isinstance(guards, dict):
            raise TypeError("auth.guards must be a mapping of guard names to settings.")

        for guard_name, guard_config in guards.items():
            if not isinstance(guard_config, dict):
                raise TypeError(f"Auth guard [{guard_name}] configuration must be a mapping.")
            driver = guard_config.get(
                "driver",
                "session" if guard_name == "web" else "token",
            )
            if driver == "token":
                TokenGuard.validate_secret()

        default_guard = config("auth.defaults.guard", "web")
        if default_guard not in guards and default_guard != "web":
            TokenGuard.validate_secret()

    def default_guard_name(self) -> str:
        from pyvlara.Support.helpers import config

        return str(config("auth.defaults.guard", "web"))

    def guard(self, name: str | None = None):
        guard_name = name or self.default_guard_name()
        if guard_name in self._guards:
            return self._guards[guard_name]

        from pyvlara.Support.helpers import config

        guard_cfg = config(f"auth.guards.{guard_name}", {}) or {}
        driver = guard_cfg.get("driver", "session" if guard_name == "web" else "token")
        provider_name = guard_cfg.get("provider", "users")
        provider_model = config(f"auth.providers.{provider_name}.model")

        if driver == "session":
            instance = SessionGuard(self.app, provider_model=provider_model)
        elif driver == "token":
            instance = TokenGuard(self.app, provider_model=provider_model)
        else:
            raise ValueError(f"Unsupported auth guard driver [{driver}].")

        self._guards[guard_name] = instance
        return instance

    def clear_request_state(self) -> None:
        for g in self._guards.values():
            if hasattr(g, "clear_cache"):
                g.clear_cache()

    def attempt(self, credentials: dict, model_cls=None):
        return self.guard().attempt(credentials, model_cls=model_cls)

    def create_token(self, user, expires_in: int | None = None) -> str:
        return self.guard("api").create_token(user, expires_in=expires_in)

    def user_from_token(self, token: str, model_cls=None):
        return self.guard("api").user_from_token(token, model_cls=model_cls)

    def login(self, user) -> None:
        self.guard().login(user)

    def login_by_id(self, user_id, model_cls=None):
        return self.guard().login_by_id(user_id, model_cls=model_cls)

    def logout(self) -> None:
        self.guard().logout()

    def user(self):
        return self.guard().user()

    def id(self):
        return self.guard().id()

    def check(self) -> bool:
        return self.guard().check()

    def guest(self) -> bool:
        return self.guard().guest()


class Auth:
    """Backward-compatible static facade helper for Auth."""

    @staticmethod
    def _manager() -> AuthManager:
        from pyvlara.Support.helpers import app

        return app(AuthManager)

    @classmethod
    def guard(cls, name: str | None = None):
        return cls._manager().guard(name)

    @classmethod
    def attempt(cls, credentials: dict, model_cls=None):
        return cls._manager().attempt(credentials, model_cls=model_cls)

    @classmethod
    def create_token(cls, user, expires_in: int | None = None) -> str:
        return cls._manager().create_token(user, expires_in=expires_in)

    @classmethod
    def user_from_token(cls, token: str, model_cls=None):
        return cls._manager().user_from_token(token, model_cls=model_cls)

    @classmethod
    def login(cls, user) -> None:
        cls._manager().login(user)

    @classmethod
    def login_by_id(cls, user_id, model_cls=None):
        return cls._manager().login_by_id(user_id, model_cls=model_cls)

    @classmethod
    def logout(cls) -> None:
        cls._manager().logout()

    @classmethod
    def user(cls):
        return cls._manager().user()

    @classmethod
    def id(cls):
        return cls._manager().id()

    @classmethod
    def check(cls) -> bool:
        return cls._manager().check()

    @classmethod
    def guest(cls) -> bool:
        return cls._manager().guest()
