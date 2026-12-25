# pyvlara-framework/src/pyvlara/Support/Env.py
import os
from contextvars import ContextVar
from pathlib import Path


class Env:
    _active_values: ContextVar[dict | None] = ContextVar(
        "pyvlara_env_values",
        default=None,
    )

    @classmethod
    def activate(cls, app) -> object:
        values = getattr(app, "_env_values", None)
        return cls._active_values.set(values if isinstance(values, dict) else None)

    @classmethod
    def reset_active(cls, token) -> None:
        cls._active_values.reset(token)

    @classmethod
    def load(cls, env_path: Path, override: bool = False, app=None) -> dict:
        """Read an app .env file and retain values for that application."""
        values = dict(os.environ)
        if not env_path.exists():
            if app is not None:
                app._env_values = values
            return values

        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()

            # Skip empty lines and comments
            if not line or line.startswith("#") or "=" not in line:
                continue

            if line.startswith("export "):
                line = line[7:].strip()

            key, value = line.split("=", 1)
            key = key.strip()
            value = cls._strip_quotes(value.strip())

            if app is not None or override or key not in values:
                values[key] = value

        if app is not None:
            app._env_values = values
        else:
            os.environ.update(values)
        return values

    @staticmethod
    def _strip_quotes(value: str) -> str:
        if len(value) >= 2 and (
            (value.startswith('"') and value.endswith('"'))
            or (value.startswith("'") and value.endswith("'"))
        ):
            return value[1:-1]
        return value

    @classmethod
    def get(cls, key: str, default=None):
        """Retrieve an environment variable and cast common types like Laravel's env()."""
        active_values = cls._active_values.get()
        raw = active_values.get(key) if active_values is not None else os.environ.get(key)
        if raw is None:
            return default

        lower = raw.lower()
        if lower in ("true", "(true)"):
            return True
        if lower in ("false", "(false)"):
            return False
        if lower in ("null", "(null)", "none"):
            return None
        if lower in ("empty", "(empty)"):
            return ""

        if raw.isdigit():
            return int(raw)

        return raw