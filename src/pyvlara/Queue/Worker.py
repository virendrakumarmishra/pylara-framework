import time
from pyvlara.Queue.Job import Job


class Worker:
    """Processes queued jobs from a queue driver."""

    def __init__(self, queue_manager):
        self.queue_manager = queue_manager

    def process_one(self, queue: str = "default", driver_name: str | None = None) -> bool:
        """
        Pop and execute a single available job.
        Returns True if a job was processed (succeeded or failed), False if queue was empty.
        """
        driver = self.queue_manager.driver(driver_name)
        record = driver.pop(queue=queue)
        if not record:
            return False

        job = None
        app_tokens = None
        try:
            from pyvlara.Support.helpers import set_current_app, reset_current_app

            app_tokens = set_current_app(self.queue_manager.app)
            job = Job.deserialize(record["payload"])
            job.handle()
            driver.delete(record["id"])
        except Exception as exc:
            attempts = int(record.get("attempts", 1))
            max_tries = int(job.tries) if job is not None else 3
            backoff = int(job.backoff) if job is not None else 0

            if attempts >= max_tries:
                if job is not None:
                    job.failed(exc)
                driver.fail(record, exc)
            else:
                driver.release(record["id"], delay_seconds=backoff)
        finally:
            if app_tokens is not None:
                from pyvlara.Support.helpers import reset_current_app
                reset_current_app(app_tokens)

        return True

    def work(
        self,
        queue: str = "default",
        sleep: float = 1.0,
        once: bool = False,
        driver_name: str | None = None,
    ) -> None:
        """Run the worker loop until interrupted (or once if once=True)."""
        if once:
            self.process_one(queue=queue, driver_name=driver_name)
            return

        print(f"Processing jobs from the [{queue}] queue... (Press Ctrl+C to stop)")
        try:
            while True:
                handled = self.process_one(queue=queue, driver_name=driver_name)
                if not handled:
                    time.sleep(sleep)
        except KeyboardInterrupt:
            print("\nWorker stopped.")