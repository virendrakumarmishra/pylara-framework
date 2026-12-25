# pyvlara-framework/src/pyvlara/Console/Command.py
import re
from abc import ABC, abstractmethod
from typing import Any


class Command(ABC):
    """Base class for custom Artisan console commands."""

    # Example: "users:sync {role=member} {--dry-run} {--limit=10}"
    signature: str = ""
    description: str = ""

    def __init__(self, app=None):
        self.app = app
        self._arguments: dict[str, Any] = {}
        self._options: dict[str, Any] = {}

    @property
    def name(self) -> str:
        """Extract the command name (first token of signature)."""
        if not self.signature.strip():
            return ""
        return self.signature.strip().split()[0]

    @abstractmethod
    def handle(self) -> int | None:
        """Execute the console command."""
        pass

    # -------------------------------------------------------------------------
    # Signature Parsing
    # -------------------------------------------------------------------------

    def parse_input(self, raw_args: list[str]) -> None:
        """Parse CLI args against `self.signature`."""
        self._arguments = {}
        self._options = {}

        tokens = self.signature.strip().split()[1:]
        arg_defs: list[tuple[str, Any, bool]] = []  # (name, default, has_default)
        opt_defs: dict[str, tuple[Any, bool]] = {}  # name -> (default, expects_value)

        for token in tokens:
            match = re.match(r"^\{(.+)\}$", token)
            if not match:
                continue
            inner = match.group(1).strip()

            if inner.startswith("--"):
                opt = inner[2:]
                if "=" in opt:
                    key, default = opt.split("=", 1)
                    opt_defs[key.strip()] = (default.strip() or None, True)
                else:
                    opt_defs[opt.strip()] = (False, False)
            else:
                if "=" in inner:
                    key, default = inner.split("=", 1)
                    arg_defs.append((key.strip(), default.strip(), True))
                elif inner.endswith("?"):
                    arg_defs.append((inner[:-1].strip(), None, True))
                else:
                    arg_defs.append((inner.strip(), None, False))

        # Populate defaults
        for name, default, _ in arg_defs:
            self._arguments[name] = default
        for name, (default, _) in opt_defs.items():
            self._options[name] = default

        # Parse incoming raw CLI tokens
        positionals: list[str] = []
        for item in raw_args:
            if item.startswith("--"):
                if "=" in item:
                    key, val = item[2:].split("=", 1)
                    self._options[key] = val
                else:
                    key = item[2:]
                    self._options[key] = True
            else:
                positionals.append(item)

        for idx, (name, _, has_default) in enumerate(arg_defs):
            if idx < len(positionals):
                self._arguments[name] = positionals[idx]
            elif not has_default:
                raise ValueError(f"Not enough arguments (missing: \"{name}\").")

    def argument(self, name: str, default: Any = None) -> Any:
        return self._arguments.get(name, default)

    def option(self, name: str, default: Any = None) -> Any:
        return self._options.get(name, default)

    # -------------------------------------------------------------------------
    # Output Helpers
    # -------------------------------------------------------------------------

    def line(self, message: str = "") -> None:
        print(message)

    def info(self, message: str) -> None:
        print(f"   INFO  {message}")

    def warn(self, message: str) -> None:
        print(f"   WARN  {message}")

    def error(self, message: str) -> None:
        print(f"   ERROR  {message}")