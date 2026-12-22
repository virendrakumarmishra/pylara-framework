# pylara-framework/src/pylara/Support/Facades/Mail.py
from pylara.Mail.Mailer import Mailer


class Mail:
    @staticmethod
    def _mailer() -> Mailer:
        from pylara.Support.helpers import app

        return app().make(Mailer)

    @classmethod
    def to(cls, *recipients: str):
        return cls._mailer().to(*recipients)

    @classmethod
    def deliver(cls, to: list[str], mailable) -> None:
        cls._mailer().deliver(to, mailable)