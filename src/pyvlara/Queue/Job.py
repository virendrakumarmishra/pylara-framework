import json
import importlib
from abc import ABC, abstractmethod
from typing import Any


class Job(ABC):
    """Base class for queueable jobs in PyVLara."""

    queue: str = "default"
    tries: int = 3
    backoff: int = 0  # Seconds to wait before retrying a failed job

    def __init__(self, *args, **kwargs):
        self._args = args
        self._kwargs = kwargs

    @abstractmethod
    def handle(self) -> None:
        """Execute the job."""
        pass

    def failed(self, exception: Exception) -> None:
        """Called when the job permanently fails after exhausting all tries."""
        pass

    @classmethod
    def dispatch(cls, *args, **kwargs):
        """Push this job onto the default queue."""
        from pyvlara.Support.Facades.Queue import Queue

        instance = cls(*args, **kwargs)
        return Queue.push(instance, queue=cls.queue)

    @classmethod
    def dispatch_after(cls, delay_seconds: int, *args, **kwargs):
        """Push this job onto the queue to run after `delay_seconds`."""
        from pyvlara.Support.Facades.Queue import Queue

        instance = cls(*args, **kwargs)
        return Queue.later(delay_seconds, instance, queue=cls.queue)

    def serialize(self) -> str:
        """Serialize job class path and constructor arguments to JSON."""
        cls = self.__class__
        payload = {
            "job": f"{cls.__module__}.{cls.__qualname__}",
            "queue": self.queue,
            "tries": self.tries,
            "backoff": self.backoff,
            "args": list(self._args),
            "kwargs": self._kwargs,
        }
        return json.dumps(payload)

    @classmethod
    def deserialize(cls, raw_payload: str) -> "Job":
        """Reconstruct a Job instance from its JSON payload."""
        data = json.loads(raw_payload)
        module_path, class_name = data["job"].rsplit(".", 1)
        module = importlib.import_module(module_path)
        job_cls = getattr(module, class_name)

        instance = job_cls(*data.get("args", []), **data.get("kwargs", {}))
        instance.queue = data.get("queue", "default")
        instance.tries = int(data.get("tries", 3))
        instance.backoff = int(data.get("backoff", 0))
        return instance