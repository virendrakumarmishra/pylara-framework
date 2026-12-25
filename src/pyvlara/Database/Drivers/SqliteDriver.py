import sqlite3
from pathlib import Path
from pyvlara.Database.Drivers.BaseDriver import DatabaseDriver, SchemaGrammar


class SqliteGrammar(SchemaGrammar):
    """SQLite schema grammar."""

    TYPE_MAP = {
        "id": "INTEGER",
        "foreign_id": "INTEGER",
        "integer": "INTEGER",
        "boolean": "INTEGER",
        "float": "REAL",
        "text": "TEXT",
        "json": "TEXT",
        "date": "DATE",
        "datetime": "DATETIME",
    }

    def compile_type(self, col) -> str:
        if col.column_type == "string":
            return f"VARCHAR({col.length or 255})"
        if col.column_type in self.TYPE_MAP:
            return self.TYPE_MAP[col.column_type]
        return col.sql_type

    def has_table(self, driver: DatabaseDriver, table: str) -> bool:
        rows = driver.select(
            "SELECT name FROM sqlite_master WHERE type='table' AND name = ?",
            [table],
        )
        return len(rows) > 0

    def has_column(self, driver: DatabaseDriver, table: str, column: str) -> bool:
        if not self.has_table(driver, table):
            return False
        cols = driver.select(f"PRAGMA table_info({self.wrap(table)})")
        return any(row["name"] == column for row in cols)

    def drop_all_tables(self, driver: DatabaseDriver) -> list[str]:
        rows = driver.select(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        dropped: list[str] = []
        driver.statement("PRAGMA foreign_keys = OFF;")
        try:
            for row in rows:
                table_name = row["name"]
                driver.statement(f"DROP TABLE IF EXISTS {self.wrap(table_name)};")
                dropped.append(table_name)
        finally:
            driver.statement("PRAGMA foreign_keys = ON;")
        return dropped


class SqliteDriver(DatabaseDriver):
    """SQLite database driver using Python's built-in sqlite3 module."""

    driver_name = "sqlite"
    placeholder = "?"

    def __init__(self, config: dict):
        super().__init__(config)
        self.grammar = SqliteGrammar()

    def connect(self):
        raw_db = str(self.config.get("database", "database/database.sqlite"))
        is_memory = raw_db == ":memory:" or raw_db.startswith("file:")
        if not is_memory:
            db_path = Path(raw_db)
            db_path.parent.mkdir(parents=True, exist_ok=True)
            target = str(db_path)
        else:
            target = raw_db

        conn = sqlite3.connect(target, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def begin_transaction(self) -> None:
        conn = self._ensure_connected()
        conn.execute("BEGIN")
        self._in_transaction = True
