# pyvlara-framework/src/pyvlara/Support/Facades/Mail.py
from pyvlara.Mail.Mailer import Mailer


class Mail:
    @staticmethod
    def _mailer() -> Mailer:
        from pyvlara.Support.helpers import app

        return app().make(Mailer)

    @classmethod
    def to(cls, *recipients: str):
        return cls._mailer().to(*recipients)

    @classmethod
    def deliver(cls, to: list[str], mailable) -> None:
        cls._mailer().deliver(to, mailable)