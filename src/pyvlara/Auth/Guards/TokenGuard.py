import base64
import binascii
import hashlib
import hmac
import json
import re
import time
from pyvlara.Auth.Guards import resolve_user_model, verify_credentials


class TokenGuard:
    """Stateless HMAC-SHA256 Bearer token guard (Laravel 'api' guard)."""

    def __init__(self, app, provider_model=None):
        self.app = app
        self._audience = (
            str(app.base_path()).replace("\\", "/").rstrip("/")
            if app is not None
            else "pyvlara:anonymous"
        )
        self._provider_model = provider_model
        self._user = None
        self._resolved = False

    def _model(self, model_cls=None):
        return resolve_user_model(self.app, model_cls or self._provider_model)

    @classmethod
    def validate_secret(cls) -> bytes:
        from pyvlara.Support.helpers import env

        key = env("APP_KEY")
        if not isinstance(key, str) or not key.strip():
            raise ValueError(
                "APP_KEY is required for token authentication. "
                "Generate one with `python artisan key:generate`."
            )

        key = key.strip()
        if key.startswith("base64:"):
            try:
                secret = base64.b64decode(key[7:].encode("ascii"), validate=True)
            except (binascii.Error, UnicodeEncodeError) as exc:
                raise ValueError("APP_KEY must contain valid base64-encoded key material.") from exc
        else:
            secret = key.encode("utf-8")

        if len(secret) < 32:
            raise ValueError("APP_KEY must contain at least 32 bytes of key material.")
        return secret

    def _secret(self) -> bytes:
        return self.validate_secret()

    def create_token(self, user, expires_in: int | None = None) -> str:
        data = {"sub": user.id, "aud": self._audience}
        if expires_in is not None:
            data["exp"] = int(time.time()) + int(expires_in)
        payload = json.dumps(data).encode("utf-8")
        b64 = base64.urlsafe_b64encode(payload).decode("ascii")
        sig = hmac.new(self._secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{b64}.{sig}"

    def user_from_token(self, token: str, model_cls=None):
        self._user = None
        self._resolved = True
        if not isinstance(token, str) or not token or "." not in token:
            return None
        if token.startswith("Bearer "):
            token = token[7:].strip()
        try:
            b64, sig = token.split(".", 1)
        except ValueError:
            return None
        if re.fullmatch(r"[0-9a-f]{64}", sig) is None:
            return None
        try:
            signing_payload = b64.encode("ascii")
        except UnicodeEncodeError:
            return None

        expected = hmac.new(
            self._secret(),
            signing_payload,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None

        try:
            payload_bytes = base64.b64decode(
                signing_payload,
                altchars=b"-_",
                validate=True,
            )
            payload = json.loads(payload_bytes)
        except (ValueError, UnicodeError, binascii.Error):
            return None

        if not isinstance(payload, dict):
            return None

        if payload.get("aud") != self._audience:
            return None

        exp = payload.get("exp")
        if exp is not None:
            if isinstance(exp, bool) or not isinstance(exp, (int, float)):
                return None
            if time.time() > exp:
                return None

        model = self._model(model_cls)
        if model is None:
            return None
        self._user = model.find(payload.get("sub"))
        self._resolved = True
        return self._user

    def user(self):
        if self._resolved:
            return self._user
        self._resolved = True
        try:
            from pyvlara.Http.Request import Request

            req = self.app.make(Request)
            token = req.header("Authorization") or req.input("token")
        except Exception:
            self._user = None
            return None
        if token:
            return self.user_from_token(token)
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
