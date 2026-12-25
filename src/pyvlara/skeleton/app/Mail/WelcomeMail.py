from pyvlara.Mail.Mailable import Mailable


class WelcomeMail(Mailable):
    """Welcome email sent to newly registered users."""

    def __init__(self, user):
        super().__init__()
        self.user = user

    def build(self) -> "WelcomeMail":
        return (
            self.subject(f"Welcome to PyVLara, {self.user.name}!")
            .view("emails.welcome", {"user": self.user})
            .text(f"Hi {self.user.name},\n\nWelcome to PyVLara! Your account is ready.")
        )
