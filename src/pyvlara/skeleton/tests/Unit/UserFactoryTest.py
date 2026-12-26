from unittest import TestCase

from database.factories.UserFactory import UserFactory


class UserFactoryTest(TestCase):
    def test_generated_users_have_unique_test_emails(self) -> None:
        users = UserFactory.new().count(3).make()
        emails = [user.email for user in users]

        self.assertEqual(len(set(emails)), 3)
        self.assertTrue(all(email.endswith("@example.test") for email in emails))
