# pyvlara-framework/src/pyvlara/Testing/TestCase.py
import unittest
from pyvlara.Testing.TestClient import TestClient
from pyvlara.Testing.TestResponse import TestResponse


class TestCase(unittest.TestCase):
    """Base test case for PyVLara HTTP and unit tests."""

    app = None
    client: TestClient | None = None

    def setUp(self) -> None:
        super().setUp()
        self.app = self.create_application()
        self.client = TestClient(self.app)

    def create_application(self):
        """Override this method if your app is bootstrapped from a custom module."""
        from bootstrap.app import app

        return app

    # -------------------------------------------------------------------------
    # In-Memory HTTP Helpers
    # -------------------------------------------------------------------------

    def get(self, path: str, headers: dict | None = None, query: dict | None = None) -> TestResponse:
        return self.client.get(path, headers=headers, query=query)

    def post(self, path: str, data=None, json=None, headers: dict | None = None) -> TestResponse:
        return self.client.post(path, data=data, json=json, headers=headers)

    def put(self, path: str, data=None, json=None, headers: dict | None = None) -> TestResponse:
        return self.client.put(path, data=data, json=json, headers=headers)

    def patch(self, path: str, data=None, json=None, headers: dict | None = None) -> TestResponse:
        return self.client.patch(path, data=data, json=json, headers=headers)

    def delete(self, path: str, headers: dict | None = None) -> TestResponse:
        return self.client.delete(path, headers=headers)

    # -------------------------------------------------------------------------
    # Database Helper
    # -------------------------------------------------------------------------

    def use_memory_database(self):
        """Swap the active Connection binding to an isolated in-memory SQLite DB."""
        from pyvlara.Database.Connection import Connection
        from pyvlara.Database.Schema import Schema

        conn = Connection(":memory:")
        self.app.instance(Connection, conn)
        Schema.set_connection(conn)
        return conn