import fnmatch
import inspect
from typing import Any, Callable


class Dispatcher:
    """Laravel-inspired Event Dispatcher for PyVLara."""

    def __init__(self, app=None):
        self.app = app
        self._listeners: dict[str, list[Any]] = {}
        self._wildcards: list[tuple[str, Any]] = []

    def _event_name(self, event: Any) -> str:
        if isinstance(event, str):
            return event
        if inspect.isclass(event):
            return f"{event.__module__}.{event.__qualname__}"
        return f"{event.__class__.__module__}.{event.__class__.__qualname__}"

    def listen(self, events: str | type | list | tuple, listener: Any) -> None:
        """Register one or more listeners for one or more events."""
        event_list = events if isinstance(events, (list, tuple)) else [events]
        for event in event_list:
            name = self._event_name(event)
            if "*" in name:
                self._wildcards.append((name, listener))
            else:
                self._listeners.setdefault(name, []).append(listener)

    def has_listeners(self, event: str | type | object) -> bool:
        name = self._event_name(event)
        if self._listeners.get(name):
            return True
        return any(fnmatch.fnmatch(name, pattern) for pattern, _ in self._wildcards)

    def forget(self, event: str | type) -> None:
        name = self._event_name(event)
        self._listeners.pop(name, None)
        self._wildcards = [(p, l) for p, l in self._wildcards if p != name]

    def flush(self) -> None:
        self._listeners.clear()
        self._wildcards.clear()

    def get_listeners(self, event_name: str) -> list[Any]:
        matched = list(self._listeners.get(event_name, []))
        for pattern, listener in self._wildcards:
            if fnmatch.fnmatch(event_name, pattern):
                matched.append(listener)
        return matched

    def _invoke_listener(self, listener: Any, event: Any, event_name: str, is_wildcard: bool = False):
        # Resolve listener class through the container if available
        if inspect.isclass(listener):
            if getattr(listener, "should_queue", False):
                return self._queue_listener(listener, event, event_name, is_wildcard=is_wildcard)

            instance = self.app.make(listener) if self.app else listener()
            handler = getattr(instance, "handle", None)
            if handler is None:
                raise AttributeError(
                    f"Listener [{listener.__name__}] must define a handle(self, event) method."
                )
            return handler(event_name, event) if is_wildcard else handler(event)

        # Callable (function, lambda, bound method)
        if callable(listener):
            return listener(event_name, event) if is_wildcard else listener(event)

        raise TypeError(f"Invalid event listener: {listener!r}")

    def _queue_listener(self, listener_cls: type, event: Any, event_name: str, is_wildcard: bool = False):
        from pyvlara.Events.CallQueuedListener import CallQueuedListener
        from pyvlara.Support.Facades.Queue import Queue

        listener_path = f"{listener_cls.__module__}.{listener_cls.__qualname__}"
        queue_name = getattr(listener_cls, "queue", "default")
        tries = int(getattr(listener_cls, "tries", 3))
        backoff = int(getattr(listener_cls, "backoff", 0))
        delay = int(getattr(listener_cls, "delay", 0))

        # Capture event class + attributes for JSON serialization
        if isinstance(event, (str, int, float, bool, list, dict, type(None))):
            event_class = None
            event_data = event
        else:
            event_class = f"{event.__class__.__module__}.{event.__class__.__qualname__}"
            event_data = dict(getattr(event, "__dict__", {}))

        job = CallQueuedListener(
            listener_class=listener_path,
            event_data=event_data,
            event_class=event_class,
            event_name=event_name,
            is_wildcard=is_wildcard,
            queue=queue_name,
            tries=tries,
            backoff=backoff,
        )

        if delay > 0:
            return Queue.later(delay, job, queue=queue_name)
        return Queue.push(job, queue=queue_name)

    def dispatch(self, event: Any, payload: Any = None, halt: bool = False) -> Any:
        """Dispatch an event to all registered listeners."""
        if isinstance(event, str):
            event_name = event
            event_obj = payload if payload is not None else event
        else:
            event_name = self._event_name(event)
            event_obj = event

        responses = []

        # 1. Exact listeners
        for listener in self._listeners.get(event_name, []):
            response = self._invoke_listener(listener, event_obj, event_name, is_wildcard=False)
            if halt and response is not None:
                return response
            if response is False:
                break
            responses.append(response)

        # 2. Wildcard listeners
        for pattern, listener in self._wildcards:
            if fnmatch.fnmatch(event_name, pattern):
                response = self._invoke_listener(listener, event_obj, event_name, is_wildcard=True)
                if halt and response is not None:
                    return response
                if response is False:
                    break
                responses.append(response)

        return None if halt else responses

    def until(self, event: Any, payload: Any = None) -> Any:
        """Dispatch an event and return the first non-None response."""
        return self.dispatch(event, payload=payload, halt=True)