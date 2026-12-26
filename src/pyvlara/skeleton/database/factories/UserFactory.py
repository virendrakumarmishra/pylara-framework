import secrets

from pyvlara.Database.Factory import Factory
from pyvlara.Support.Facades.Hash import Hash
from app.Models.User import User


class UserFactory(Factory):
    model = User

    def definition(self) -> dict:
        return {
            "name": "Test User",
            "email": f"user-{secrets.token_hex(6)}@example.test",
            "password": Hash.make("password"),
        }