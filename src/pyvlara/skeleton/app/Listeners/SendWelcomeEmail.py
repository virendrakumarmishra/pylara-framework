from app.Events.UserRegistered import UserRegistered
from app.Mail.WelcomeMail import WelcomeMail
from pyvlara.Support.Facades.Mail import Mail


class SendWelcomeEmail:
    """Listener that sends a welcome email when UserRegistered is dispatched."""

    def handle(self, event: UserRegistered) -> None:
        Mail.to(event.user.email).send(WelcomeMail(event.user))
