from pyvlara.Queue.Drivers.DatabaseDriver import DatabaseDriver
from pyvlara.Queue.Drivers.SyncDriver import SyncDriver
from pyvlara.Queue.Job import Job


class QueueManager:
    """Manages queue connections/drivers configured in config/queue.py."""

    def __init__(self, app):
        self.app = app
        self._drivers: dict[str, object] = {}

    def default_driver_name(self) -> str:
        from pyvlara.Support.Config import Config

        config = self.app.make(Config)
        return str(config.get("queue.default", "sync")).lower()

    def driver(self, name: str | None = None):
        driver_name = (name or self.default_driver_name()).lower()
        if driver_name in self._drivers:
            return self._drivers[driver_name]

        if driver_name == "sync":
            instance = SyncDriver(self.app)
        elif driver_name == "database":
            from pyvlara.Database.Connection import Connection
            from pyvlara.Support.Config import Config

            config = self.app.make(Config)
            table = config.get("queue.connections.database.table", "jobs")
            failed_table = config.get("queue.connections.database.failed_table", "failed_jobs")
            instance = DatabaseDriver(self.app.make(Connection), table=table, failed_table=failed_table)
        else:
            raise ValueError(f"Unsupported queue driver [{driver_name}].")

        self._drivers[driver_name] = instance
        return instance

    def push(self, job: Job, queue: str = "default"):
        return self.driver().push(job, queue=queue)

    def later(self, delay_seconds: int, job: Job, queue: str = "default"):
        return self.driver().later(delay_seconds, job, queue=queue)