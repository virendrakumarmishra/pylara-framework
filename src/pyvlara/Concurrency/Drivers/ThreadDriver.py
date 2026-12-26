import threading
from concurrent.futures import ThreadPoolExecutor
from pyvlara.Concurrency.Drivers.BaseDriver import (
    ConcurrencyDriver,
    Tasks,
    format_results,
    normalize_tasks,
)


class ThreadDriver(ConcurrencyDriver):
    """Bounded thread-pool driver supporting inline lambdas and closures."""

    driver_name = "thread"

    def __init__(self, config: dict | None = None, error_handler=None):
        super().__init__(config, error_handler=error_handler)
        self.max_workers = max(1, int(self.config.get("max_workers", 8)))
        self._executor = ThreadPoolExecutor(max_workers=self.max_workers)

    def run(self, tasks: Tasks, timeout: float | None = None) -> list | dict:
        is_dict, keys, fns = normalize_tasks(tasks)
        if not fns:
            return {} if is_dict else []

        futures = [self._executor.submit(fn) for fn in fns]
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

        def _execute(fn):
            try:
                fn()
            except Exception as exc:
                self._report_error(exc)

        for fn in fns:
            t = threading.Thread(target=_execute, args=(fn,), daemon=True)
            t.start()

    def shutdown(self, wait: bool = False) -> None:
        self._executor.shutdown(wait=wait)
