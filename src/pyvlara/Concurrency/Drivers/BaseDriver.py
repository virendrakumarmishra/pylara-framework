from abc import ABC, abstractmethod
from typing import Any, Callable


Tasks = list[Callable[[], Any]] | tuple[Callable[[], Any], ...] | dict[str, Callable[[], Any]]


def normalize_tasks(tasks: Tasks) -> tuple[bool, list[str | int], list[Callable[[], Any]]]:
    """Normalize a list/tuple/dict of callables into (is_dict, keys, callables)."""
    if isinstance(tasks, dict):
        keys = list(tasks.keys())
        fns = list(tasks.values())
        return True, keys, fns
    if isinstance(tasks, (list, tuple)):
        fns = list(tasks)
        return False, list(range(len(fns))), fns
    raise TypeError("Concurrency tasks must be a list, tuple, or dict of callables.")


def format_results(is_dict: bool, keys: list, values: list) -> list | dict:
    return dict(zip(keys, values)) if is_dict else values


class ConcurrencyDriver(ABC):
    """Base interface for concurrency execution drivers."""

    driver_name: str = ""

    def __init__(self, config: dict | None = None, error_handler: Callable[[Exception], None] | None = None):
        self.config = dict(config or {})
        self.error_handler = error_handler

    def _report_error(self, exc: Exception) -> None:
        if self.error_handler is not None:
            try:
                self.error_handler(exc)
            except Exception:
                pass

    @abstractmethod
    def run(self, tasks: Tasks, timeout: float | None = None) -> list | dict:
        pass

    @abstractmethod
    def defer(self, tasks: Tasks) -> None:
        pass
