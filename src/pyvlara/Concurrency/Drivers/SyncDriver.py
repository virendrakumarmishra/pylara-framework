from pyvlara.Concurrency.Drivers.BaseDriver import (
    ConcurrencyDriver,
    Tasks,
    format_results,
    normalize_tasks,
)


class SyncDriver(ConcurrencyDriver):
    """Sequential driver for deterministic testing and debugging."""

    driver_name = "sync"

    def run(self, tasks: Tasks, timeout: float | None = None) -> list | dict:
        is_dict, keys, fns = normalize_tasks(tasks)
        if not fns:
            return {} if is_dict else []
        results = [fn() for fn in fns]
        return format_results(is_dict, keys, results)

    def defer(self, tasks: Tasks) -> None:
        _, _, fns = normalize_tasks(tasks)
        for fn in fns:
            try:
                fn()
            except Exception as exc:
                self._report_error(exc)
