from pyvlara.Queue.QueueManager import QueueManager
from pyvlara.Support.helpers import app


class Queue:
    """Static Facade for PyVLara's QueueManager."""

    @staticmethod
    def _manager() -> QueueManager:
        return app(QueueManager)

    @classmethod
    def driver(cls, name: str | None = None):
        return cls._manager().driver(name)

    @classmethod
    def push(cls, job, queue: str = "default"):
        return cls._manager().push(job, queue=queue)

    @classmethod
    def later(cls, delay_seconds: int, job, queue: str = "default"):
        return cls._manager().later(delay_seconds, job, queue=queue)