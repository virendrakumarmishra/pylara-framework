# pylara-framework/src/pylara/Auth/AuthManager.py
import base64
import hashlib
import hmac
import json
from pylara.Auth.Hash import Hash


class AuthManager:
    def __init__(self, app):
        self.app = app
        self._user = None

    def attempt(self, credentials: dict, model_cls=None) -> str | None:
        """Verify email/password against the User model and return a signed token."""
        from pylara.Support.helpers import config

        if model_cls is None:
            model_cls = config("auth.providers.users.model")

        email = credentials.get("email")
        password = credentials.get("password")
        if not email or not password or model_cls is None:
            return None

        user = model_cls.where("email", email).first()
        if not user:
            return None

        stored_password = getattr(user, "password", None)
        if not stored_password or not Hash.check(password, stored_password):
            return None

        self._user = user
        return self.create_token(user)

    def create_token(self, user) -> str:
        """Generate an HMAC-SHA256 signed token bound to APP_KEY."""
        from pylara.Support.helpers import env

        secret = str(env("APP_KEY", "pylara-fallback-secret")).encode("utf-8")
        payload = json.dumps({"sub": user.id}).encode("utf-8")
        b64_payload = base64.urlsafe_b64encode(payload).decode("ascii")
        sig = hmac.new(secret, b64_payload.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{b64_payload}.{sig}"

    def user_from_token(self, token: str, model_cls=None):
        """Validate a bearer token and resolve the authenticated user model."""
        from pylara.Support.helpers import config, env

        if not token or "." not in token:
            return None

        if token.startswith("Bearer "):
            token = token[7:].strip()

        try:
            b64_payload, sig = token.split(".", 1)
            secret = str(env("APP_KEY", "pylara-fallback-secret")).encode("utf-8")
            expected_sig = hmac.new(secret, b64_payload.encode("ascii"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected_sig):
                return None

            payload = json.loads(base64.urlsafe_b64decode(b64_payload.encode("ascii")))
            if model_cls is None:
                model_cls = config("auth.providers.users.model")
            self._user = model_cls.find(payload.get("sub"))
            return self._user
        except Exception:
            return None

    def user(self):
        return self._user

    def check(self) -> bool:
        return self._user is not None


class Auth:
    """Static facade-style helper for Auth.attempt() and Auth.user()."""

    @staticmethod
    def _manager() -> AuthManager:
        from pylara.Support.helpers import app

        return app(AuthManager)

    @classmethod
    def attempt(cls, credentials: dict, model_cls=None) -> str | None:
        return cls._manager().attempt(credentials, model_cls=model_cls)

    @classmethod
    def user(cls):
        return cls._manager().user()

    @classmethod
    def check(cls) -> bool:
        return cls._manager().check()

    @classmethod
    def user_from_token(cls, token: str):
        return cls._manager().user_from_token(token)