from pyvlara.Concurrency.Drivers import (
    ConcurrencyDriver,
    ProcessDriver,
    SyncDriver,
    ThreadDriver,
)
from pyvlara.Concurrency.Drivers.BaseDriver import Tasks


class ConcurrencyManager:
    """Manages pluggable concurrency drivers for parallel and deferred task execution."""

    _driver_classes: dict[str, type[ConcurrencyDriver]] = {
        "thread": ThreadDriver,
        "process": ProcessDriver,
        "sync": SyncDriver,
    }

    def __init__(self, app=None, config: dict | None = None):
        self.app = app
        self.config = dict(config or {})
        self._drivers: dict[str, ConcurrencyDriver] = {}

    @classmethod
    def extend(cls, name: str, driver_cls: type[ConcurrencyDriver]) -> None:
        """Register a custom concurrency driver."""
        if not issubclass(driver_cls, ConcurrencyDriver):
            raise TypeError("Custom driver must inherit from ConcurrencyDriver.")
        cls._driver_classes[name.lower()] = driver_cls

    def _error_handler(self, exc: Exception) -> None:
        if self.app is None:
            return
        try:
            from pyvlara.Log.Logger import Logger

            self.app.make(Logger).error(f"Deferred concurrency task failed: {type(exc).__name__}: {exc}")
        except Exception:
            pass

    def default_driver_name(self) -> str:
        return str(self.config.get("default", "thread")).lower()

    def driver(self, name: str | None = None) -> ConcurrencyDriver:
        driver_name = (name or self.default_driver_name()).lower()
        if driver_name in self._drivers:
            return self._drivers[driver_name]

        driver_cls = self._driver_classes.get(driver_name)
        if driver_cls is None:
            supported = ", ".join(sorted(self._driver_classes.keys()))
            raise ValueError(
                f"Unsupported concurrency driver [{driver_name}]. Supported: {supported}"
            )

        driver_cfg = (self.config.get("drivers", {}) or {}).get(driver_name, {})
        instance = driver_cls(config=driver_cfg, error_handler=self._error_handler)
        self._drivers[driver_name] = instance
        return instance

    def run(self, tasks: Tasks, timeout: float | None = None, driver: str | None = None) -> list | dict:
        return self.driver(driver).run(tasks, timeout=timeout)

    def defer(self, tasks: Tasks, driver: str | None = None) -> None:
        self.driver(driver).defer(tasks)
