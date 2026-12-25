from pyvlara.Queue.Job import Job


class SyncDriver:
    """Executes jobs immediately in-process without a background worker."""

    def __init__(self, app=None):
        self.app = app

    def push(self, job: Job, queue: str = "default") -> int:
        if self.app is not None:
            from pyvlara.Support.helpers import set_current_app, reset_current_app
            app_tokens = set_current_app(self.app)
            try:
                job.handle()
            finally:
                reset_current_app(app_tokens)
        else:
            job.handle()
        return 0

    def later(self, delay_seconds: int, job: Job, queue: str = "default") -> int:
        if self.app is not None:
            from pyvlara.Support.helpers import set_current_app, reset_current_app
            app_tokens = set_current_app(self.app)
            try:
                job.handle()
            finally:
                reset_current_app(app_tokens)
        else:
            job.handle()
        return 0

    def pop(self, queue: str = "default"):
        return None

    def delete(self, job_id: int) -> None:
        pass

    def release(self, job_id: int, delay_seconds: int = 0) -> None:
        pass

    def fail(self, job_record: dict, exception: Exception) -> None:
        pass