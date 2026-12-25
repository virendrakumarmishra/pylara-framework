import time
import traceback
from datetime import datetime, timezone
from pyvlara.Queue.Job import Job


class DatabaseDriver:
    """Database-backed queue driver using PyVLara's multi-DB Connection."""

    def __init__(self, connection, table: str = "jobs", failed_table: str = "failed_jobs"):
        self.connection = connection
        self.table = table
        self.failed_table = failed_table

    def push(self, job: Job, queue: str = "default") -> int:
        return self.later(0, job, queue=queue)

    def later(self, delay_seconds: int, job: Job, queue: str = "default") -> int:
        now = int(time.time())
        available_at = now + max(0, int(delay_seconds))
        payload = job.serialize()

        return self.connection.insert(
            f"INSERT INTO {self.table} (queue, payload, attempts, reserved_at, available_at, created_at) "
            f"VALUES (?, ?, ?, ?, ?, ?)",
            [queue, payload, 0, None, available_at, now],
        )

    def pop(self, queue: str = "default") -> dict | None:
        now = int(time.time())
        rows = self.connection.select(
            f"SELECT * FROM {self.table} "
            f"WHERE queue = ? AND reserved_at IS NULL AND available_at <= ? "
            f"ORDER BY id ASC LIMIT 1",
            [queue, now],
        )
        if not rows:
            return None

        record = dict(rows[0])
        new_attempts = int(record.get("attempts", 0)) + 1

        self.connection.statement(
            f"UPDATE {self.table} SET reserved_at = ?, attempts = ? WHERE id = ?",
            [now, new_attempts, record["id"]],
        )
        record["reserved_at"] = now
        record["attempts"] = new_attempts
        return record

    def delete(self, job_id: int) -> None:
        self.connection.statement(f"DELETE FROM {self.table} WHERE id = ?", [job_id])

    def release(self, job_id: int, delay_seconds: int = 0) -> None:
        available_at = int(time.time()) + max(0, int(delay_seconds))
        self.connection.statement(
            f"UPDATE {self.table} SET reserved_at = NULL, available_at = ? WHERE id = ?",
            [available_at, job_id],
        )

    def fail(self, job_record: dict, exception: Exception) -> None:
        failed_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        exc_text = "".join(traceback.format_exception(type(exception), exception, exception.__traceback__))

        self.connection.insert(
            f"INSERT INTO {self.failed_table} (connection, queue, payload, exception, failed_at) "
            f"VALUES (?, ?, ?, ?, ?)",
            ["database", job_record.get("queue", "default"), job_record.get("payload", ""), exc_text, failed_at],
        )
        self.delete(job_record["id"])