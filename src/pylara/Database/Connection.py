# pylara-framework/src/pylara/Database/Connection.py
import sqlite3
from pathlib import Path


class Connection:
    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.database_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")

    def select(self, sql: str, bindings: list | tuple = ()) -> list[dict]:
        """Execute a SELECT query and return rows as dictionaries."""
        cursor = self._conn.execute(sql, tuple(bindings))
        return [dict(row) for row in cursor.fetchall()]

    def insert(self, sql: str, bindings: list | tuple = ()) -> int:
        """Execute an INSERT query and return the newly inserted row ID."""
        cursor = self._conn.execute(sql, tuple(bindings))
        self._conn.commit()
        return cursor.lastrowid

    def statement(self, sql: str, bindings: list | tuple = ()) -> int:
        """Execute an UPDATE, DELETE, or DDL statement and return affected row count."""
        cursor = self._conn.execute(sql, tuple(bindings))
        self._conn.commit()
        return cursor.rowcount

    def execute(self, sql: str, params: list | tuple = ()):
        cursor = self._conn.cursor()
        cursor.execute(sql, list(params))
        self._conn.commit()
        return cursor

    def close(self) -> None:
        self._conn.close()