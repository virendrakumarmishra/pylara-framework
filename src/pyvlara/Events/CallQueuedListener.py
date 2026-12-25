# pyvlara-framework/src/pyvlara/Events/CallQueuedListener.py
import importlib
from pyvlara.Queue.Job import Job


class CallQueuedListener(Job):
    """Job wrapper that executes a queued Event listener in the background."""

    def __init__(
        self,
        listener_class: str,
        event_data=None,
        event_class: str | None = None,
        event_name: str | None = None,
        is_wildcard: bool = False,
        queue: str = "default",
        tries: int = 3,
        backoff: int = 0,
    ):
        super().__init__(
            listener_class=listener_class,
            event_data=event_data,
            event_class=event_class,
            event_name=event_name,
            is_wildcard=is_wildcard,
            queue=queue,
            tries=tries,
            backoff=backoff,
        )
        self.listener_class = listener_class
        self.event_data = event_data
        self.event_class = event_class
        self.event_name = event_name
        self.is_wildcard = is_wildcard
        self.queue = queue
        self.tries = tries
        self.backoff = backoff

    @staticmethod
    def _import_class(dotted_path: str):
        module_path, class_name = dotted_path.rsplit(".", 1)
        module = importlib.import_module(module_path)
        return getattr(module, class_name)

    def _rebuild_event(self):
        if self.event_class and isinstance(self.event_data, dict):
            evt_cls = self._import_class(self.event_class)
            instance = evt_cls.__new__(evt_cls)
            instance.__dict__.update(self.event_data)
            return instance
        return self.event_data

    def handle(self) -> None:
        from pyvlara.Support.helpers import app

        listener_cls = self._import_class(self.listener_class)
        try:
            instance = app().make(listener_cls)
        except Exception:
            instance = listener_cls()

        event = self._rebuild_event()
        if self.is_wildcard:
            instance.handle(self.event_name, event)
        else:
            instance.handle(event)