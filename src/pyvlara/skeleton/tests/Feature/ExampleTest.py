from pyvlara.Testing import TestCase


class ExampleTest(TestCase):
    def test_homepage_returns_successful_response(self) -> None:
        response = self.get("/")
        response.assert_status(200)

    def test_user_creation_requires_csrf_token(self) -> None:
        response = self.post(
            "/users",
            data={
                "name": "Test User",
                "email": "test@example.test",
                "password": "password123",
                "password_confirmation": "password123",
            },
        )
        response.assert_status(419)