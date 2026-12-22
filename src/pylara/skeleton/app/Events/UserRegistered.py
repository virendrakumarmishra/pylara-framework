class UserRegistered:
    """Fired whenever a new user is created."""

    def __init__(self, user):
        self.user = user
