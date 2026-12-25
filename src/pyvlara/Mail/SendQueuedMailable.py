# pyvlara-framework/src/pyvlara/Mail/SendQueuedMailable.py
import importlib
from pyvlara.Queue.Job import Job


class SendQueuedMailable(Job):
    def __init__(self, mailable_class: str, mailable_data: dict, to: list[str], queue: str = "default"):
        super().__init__(
            mailable_class=mailable_class,
            mailable_data=mailable_data,
            to=to,
            queue=queue,
        )
        self.mailable_class = mailable_class
        self.mailable_data = mailable_data
        self.to = to
        self.queue = queue

    def handle(self) -> None:
        from pyvlara.Mail.Mailer import Mailer
        from pyvlara.Support.helpers import app

        module_path, class_name = self.mailable_class.rsplit(".", 1)
        module = importlib.import_module(module_path)
        cls = getattr(module, class_name)

        instance = cls.__new__(cls)
        instance.__dict__.update(self.mailable_data)

        mailer = app().make(Mailer)
        mailer.deliver(self.to, instance)