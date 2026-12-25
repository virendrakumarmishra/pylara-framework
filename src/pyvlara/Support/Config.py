# pyvlara-framework/src/pyvlara/Support/Config.py
import importlib.util
from pathlib import Path


class Config:
    def __init__(self, items: dict = None):
        self._items: dict = items or {}

    def load_directory(self, config_dir: Path) -> None:
        """Dynamically load all .py files from the application's config/ directory."""
        if not config_dir.exists():
            return

        for file_path in sorted(config_dir.glob("*.py")):
            if file_path.name.startswith("_"):
                continue

            namespace = file_path.stem  # e.g., 'app' from 'app.py'
            spec = importlib.util.spec_from_file_location(
                f"pyvlara_config_{namespace}", str(file_path)
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if hasattr(module, "CONFIG") and isinstance(module.CONFIG, dict):
                self._items[namespace] = module.CONFIG

    def get(self, key: str, default=None):
        """Access nested config values using dot notation (e.g., 'app.name')."""
        current = self._items
        for segment in key.split("."):
            if isinstance(current, dict) and segment in current:
                current = current[segment]
            else:
                return default
        return current

    def set(self, key: str, value) -> None:
        """Set a nested configuration value at runtime using dot notation."""
        segments = key.split(".")
        current = self._items
        for segment in segments[:-1]:
            if segment not in current or not isinstance(current[segment], dict):
                current[segment] = {}
            current = current[segment]
        current[segments[-1]] = value

    def all(self) -> dict:
        return self._items