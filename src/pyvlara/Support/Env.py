# pyvlara-framework/src/pyvlara/Support/Env.py
import os
from pathlib import Path


class Env:
    @classmethod
    def load(cls, env_path: Path, override: bool = False) -> None:
        """Read a .env file and populate os.environ with parsed key-value pairs."""
        if not env_path.exists():
            return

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

            if override or key not in os.environ:
                os.environ[key] = value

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
        raw = os.environ.get(key)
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