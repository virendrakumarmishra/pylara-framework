from pyvlara.Concurrency.ConcurrencyManager import ConcurrencyManager
from pyvlara.Concurrency.Drivers.BaseDriver import Tasks


class Concurrency:
    """Static facade for executing concurrent and deferred tasks."""

    @staticmethod
    def _manager() -> ConcurrencyManager:
        from pyvlara.Support.helpers import app

        return app(ConcurrencyManager)

    @classmethod
    def driver(cls, name: str | None = None):
        return cls._manager().driver(name)

    @classmethod
    def run(cls, tasks: Tasks, timeout: float | None = None, driver: str | None = None) -> list | dict:
        return cls._manager().run(tasks, timeout=timeout, driver=driver)

    @classmethod
    def defer(cls, tasks: Tasks, driver: str | None = None) -> None:
        cls._manager().defer(tasks, driver=driver)

    @classmethod
    def extend(cls, name: str, driver_cls) -> None:
        ConcurrencyManager.extend(name, driver_cls)
