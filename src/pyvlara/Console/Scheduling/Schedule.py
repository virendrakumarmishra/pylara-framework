# pyvlara-framework/src/pyvlara/Console/Scheduling/Schedule.py
import shlex
from datetime import datetime
from typing import Callable
from pyvlara.Console.Scheduling.ScheduledEvent import ScheduledEvent


class Schedule:
    """Registers and manages scheduled console tasks."""

    def __init__(self, app=None):
        self.app = app
        self._events: list[ScheduledEvent] = []

    def events(self) -> list[ScheduledEvent]:
        return list(self._events)

    def due_events(self, now: datetime | None = None) -> list[ScheduledEvent]:
        return [event for event in self._events if event.is_due(now)]

    def call(self, callback: Callable, description: str = "") -> ScheduledEvent:
        """Schedule a Python callable."""
        label = description or getattr(callback, "__name__", "Closure")
        event = ScheduledEvent(callback, description=label)
        self._events.append(event)
        return event

    def command(self, command_line: str) -> ScheduledEvent:
        """Schedule an Artisan command (e.g., 'queue:work --once')."""
        from pyvlara.Console.Artisan import Artisan

        def _runner():
            tokens = shlex.split(command_line)
            Artisan(self.app).handle(["artisan", *tokens])

        event = ScheduledEvent(_runner, description=f"artisan {command_line}")
        self._events.append(event)
        return event

    def job(self, job_cls, *args, **kwargs) -> ScheduledEvent:
        """Schedule a queued Job class to be dispatched when due."""
        def _runner():
            job_cls.dispatch(*args, **kwargs)

        event = ScheduledEvent(_runner, description=f"Job: {job_cls.__name__}")
        self._events.append(event)
        return event