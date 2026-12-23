import base64
import hashlib
import hmac
import json
import time
from pylara.Auth.Guards import resolve_user_model, verify_credentials


class TokenGuard:
    """Stateless HMAC-SHA256 Bearer token guard (Laravel 'api' guard)."""

    def __init__(self, app, provider_model=None):
        self.app = app
        self._provider_model = provider_model
        self._user = None
        self._resolved = False

    def _model(self, model_cls=None):
        return resolve_user_model(self.app, model_cls or self._provider_model)

    def _secret(self) -> bytes:
        from pylara.Support.helpers import env

        return str(env("APP_KEY", "pylara-fallback-secret")).encode("utf-8")

    def create_token(self, user, expires_in: int | None = None) -> str:
        data = {"sub": user.id}
        if expires_in is not None:
            data["exp"] = int(time.time()) + int(expires_in)
        payload = json.dumps(data).encode("utf-8")
        b64 = base64.urlsafe_b64encode(payload).decode("ascii")
        sig = hmac.new(self._secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{b64}.{sig}"

    def user_from_token(self, token: str, model_cls=None):
        if not token or "." not in token:
            return None
        if token.startswith("Bearer "):
            token = token[7:].strip()
        try:
            b64, sig = token.split(".", 1)
            expected = hmac.new(self._secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                return None
            payload = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")))
            exp = payload.get("exp")
            if exp is not None and time.time() > exp:
                return None
            model = self._model(model_cls)
            if model is None:
                return None
            self._user = model.find(payload.get("sub"))
            self._resolved = True
            return self._user
        except Exception:
            return None

    def user(self):
        if self._resolved:
            return self._user
        self._resolved = True
        try:
            from pylara.Http.Request import Request

            req = self.app.make(Request)
            token = req.header("Authorization") or req.input("token")
            if token:
                return self.user_from_token(token)
        except Exception:
            pass
        self._user = None
        return None

    def id(self):
        u = self.user()
        return getattr(u, "id", None) if u is not None else None

    def check(self) -> bool:
        return self.user() is not None

    def guest(self) -> bool:
        return not self.check()

    def attempt(self, credentials: dict, model_cls=None, expires_in: int | None = None) -> str | None:
        user = verify_credentials(credentials, self._model(model_cls))
        if not user:
            return None
        self._user = user
        self._resolved = True
        return self.create_token(user, expires_in=expires_in)

    def login(self, user) -> None:
        self._user = user
        self._resolved = True

    def logout(self) -> None:
        self._user = None
        self._resolved = True

    def clear_cache(self) -> None:
        self._user = None
        self._resolved = False
