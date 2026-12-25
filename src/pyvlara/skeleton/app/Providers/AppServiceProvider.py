from app.Events.UserRegistered import UserRegistered
from app.Listeners.SendWelcomeEmail import SendWelcomeEmail
from pyvlara.Support.Facades.Event import Event


class AppServiceProvider:
    def __init__(self, app):
        self.app = app

    def boot(self) -> None:
        """Register application events, listeners, and observers."""
        Event.listen(UserRegistered, SendWelcomeEmail)
