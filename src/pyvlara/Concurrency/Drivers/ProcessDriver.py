import threading
from concurrent.futures import ProcessPoolExecutor
from pyvlara.Concurrency.Drivers.BaseDriver import (
    ConcurrencyDriver,
    Tasks,
    format_results,
    normalize_tasks,
)


class ProcessDriver(ConcurrencyDriver):
    """Bounded process-pool driver for CPU-bound picklable top-level callables."""

    driver_name = "process"

    def __init__(self, config: dict | None = None, error_handler=None):
        super().__init__(config, error_handler=error_handler)
        self.max_workers = max(1, int(self.config.get("max_workers", 4)))

    def run(self, tasks: Tasks, timeout: float | None = None) -> list | dict:
        is_dict, keys, fns = normalize_tasks(tasks)
        if not fns:
            return {} if is_dict else []

        with ProcessPoolExecutor(max_workers=min(self.max_workers, len(fns))) as executor:
            futures = [executor.submit(fn) for fn in fns]
            try:
                results = [f.result(timeout=timeout) for f in futures]
            except Exception:
                for f in futures:
                    f.cancel()
                raise
        return format_results(is_dict, keys, results)

    def defer(self, tasks: Tasks) -> None:
        _, _, fns = normalize_tasks(tasks)
        if not fns:
            return

        def _bg():
            try:
                self.run(fns)
            except Exception as exc:
                self._report_error(exc)

        threading.Thread(target=_bg, daemon=True).start()
