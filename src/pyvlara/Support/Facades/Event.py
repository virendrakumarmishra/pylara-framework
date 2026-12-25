from pyvlara.Events.Dispatcher import Dispatcher
from pyvlara.Support.helpers import app


class Event:
    """Static Facade for PyVLara's Event Dispatcher."""

    @staticmethod
    def _dispatcher() -> Dispatcher:
        return app(Dispatcher)

    @classmethod
    def listen(cls, events, listener) -> None:
        cls._dispatcher().listen(events, listener)

    @classmethod
    def dispatch(cls, event, payload=None, halt: bool = False):
        return cls._dispatcher().dispatch(event, payload=payload, halt=halt)

    @classmethod
    def until(cls, event, payload=None):
        return cls._dispatcher().until(event, payload=payload)

    @classmethod
    def has_listeners(cls, event) -> bool:
        return cls._dispatcher().has_listeners(event)

    @classmethod
    def forget(cls, event) -> None:
        cls._dispatcher().forget(event)

    @classmethod
    def flush(cls) -> None:
        cls._dispatcher().flush()