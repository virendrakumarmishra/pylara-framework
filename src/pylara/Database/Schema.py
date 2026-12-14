# pylara-framework/src/pylara/Database/Schema.py
import importlib.util
from pathlib import Path
from typing import Callable


class ColumnDefinition:
    def __init__(self, name: str, sql_type: str):
        self.name = name
        self.sql_type = sql_type
        self._nullable = False
        self._unique = False
        self._primary = False
        self._autoincrement = False
        self._default = None
        self._has_default = False

    def nullable(self) -> "ColumnDefinition":
        self._nullable = True
        return self

    def unique(self) -> "ColumnDefinition":
        self._unique = True
        return self

    def default(self, value) -> "ColumnDefinition":
        self._default = value
        self._has_default = True
        return self

    def to_sql(self) -> str:
        parts = [f'"{self.name}"', self.sql_type]
        if self._primary:
            parts.append("PRIMARY KEY")
        if self._autoincrement:
            parts.append("AUTOINCREMENT")
        if not self._nullable and not self._primary:
            parts.append("NOT NULL")
        if self._unique:
            parts.append("UNIQUE")
        if self._has_default:
            if self._default is None:
                parts.append("DEFAULT NULL")
            elif isinstance(self._default, bool):
                parts.append(f"DEFAULT {1 if self._default else 0}")
            elif isinstance(self._default, (int, float)):
                parts.append(f"DEFAULT {self._default}")
            else:
                escaped = str(self._default).replace("'", "''")
                parts.append(f"DEFAULT '{escaped}'")
        return " ".join(parts)


class Blueprint:
    def __init__(self, table: str, mode: str = "create"):
        self.table = table
        self.mode = mode  # "create" or "alter"
        self.columns: list[ColumnDefinition] = []
        self.dropped_columns: list[str] = []

    def id(self, name: str = "id") -> ColumnDefinition:
        col = ColumnDefinition(name, "INTEGER")
        col._primary = True
        col._autoincrement = True
        self.columns.append(col)
        return col

    def foreign_id(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "INTEGER")
        self.columns.append(col)
        return col

    def string(self, name: str, length: int = 255) -> ColumnDefinition:
        col = ColumnDefinition(name, f"VARCHAR({length})")
        self.columns.append(col)
        return col

    def text(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "TEXT")
        self.columns.append(col)
        return col

    def integer(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "INTEGER")
        self.columns.append(col)
        return col

    def boolean(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "INTEGER")
        self.columns.append(col)
        return col

    def float(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "REAL")
        self.columns.append(col)
        return col

    def date(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "DATE")
        self.columns.append(col)
        return col

    def datetime(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "DATETIME")
        self.columns.append(col)
        return col

    def json(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "TEXT")
        self.columns.append(col)
        return col

    def timestamps(self) -> None:
        self.string("created_at").nullable()
        self.string("updated_at").nullable()

    def drop_column(self, *names: str) -> None:
        self.dropped_columns.extend(names)

    def to_sql(self) -> str:
        cols_sql = ",\n    ".join(col.to_sql() for col in self.columns)
        return f'CREATE TABLE IF NOT EXISTS "{self.table}" (\n    {cols_sql}\n);'

    def to_alter_statements(self) -> list[str]:
        statements: list[str] = []
        for col in self.columns:
            statements.append(f'ALTER TABLE "{self.table}" ADD COLUMN {col.to_sql()};')
        for col_name in self.dropped_columns:
            statements.append(f'ALTER TABLE "{self.table}" DROP COLUMN "{col_name}";')
        return statements


class Schema:
    _connection = None

    @classmethod
    def set_connection(cls, connection) -> None:
        cls._connection = connection

    @classmethod
    def _conn(cls):
        if cls._connection is None:
            from pylara.Database.Connection import Connection
            from pylara.Support.helpers import app

            cls._connection = app(Connection)
        return cls._connection

    @classmethod
    def create(cls, table: str, callback: Callable[[Blueprint], None]) -> None:
        blueprint = Blueprint(table, mode="create")
        callback(blueprint)
        cls._conn().execute(blueprint.to_sql())

    @classmethod
    def table(cls, table: str, callback: Callable[[Blueprint], None]) -> None:
        blueprint = Blueprint(table, mode="alter")
        callback(blueprint)
        for sql in blueprint.to_alter_statements():
            cls._conn().execute(sql)

    @classmethod
    def rename(cls, from_table: str, to_table: str) -> None:
        cls._conn().execute(f'ALTER TABLE "{from_table}" RENAME TO "{to_table}";')

    @classmethod
    def drop(cls, table: str) -> None:
        cls._conn().execute(f'DROP TABLE "{table}";')

    @classmethod
    def drop_if_exists(cls, table: str) -> None:
        cls._conn().execute(f'DROP TABLE IF EXISTS "{table}";')

    @classmethod
    def has_table(cls, table: str) -> bool:
        rows = cls._conn().select(
            "SELECT name FROM sqlite_master WHERE type='table' AND name = ?",
            [table],
        )
        return len(rows) > 0

    @classmethod
    def has_column(cls, table: str, column: str) -> bool:
        if not cls.has_table(table):
            return False
        cols = cls._conn().select(f'PRAGMA table_info("{table}")')
        return any(row["name"] == column for row in cols)

    @classmethod
    def drop_all_tables(cls) -> list[str]:
        conn = cls._conn()
        rows = conn.select(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        dropped: list[str] = []
        conn.execute("PRAGMA foreign_keys = OFF;")
        try:
            for row in rows:
                table_name = row["name"]
                conn.execute(f'DROP TABLE IF EXISTS "{table_name}";')
                dropped.append(table_name)
        finally:
            conn.execute("PRAGMA foreign_keys = ON;")
        return dropped


class Migrator:
    def __init__(self, connection, migrations_path: Path):
        self.connection = connection
        self.migrations_path = Path(migrations_path)
        Schema.set_connection(connection)

    def ensure_repository(self) -> None:
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS migrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                migration VARCHAR(255) NOT NULL,
                batch INTEGER NOT NULL DEFAULT 1
            );
            """
        )
        # Backward compatibility if migrations table was created before 'batch' existed
        if not Schema.has_column("migrations", "batch"):
            self.connection.execute(
                "ALTER TABLE migrations ADD COLUMN batch INTEGER NOT NULL DEFAULT 1;"
            )

    def _get_migration_files(self) -> list[Path]:
        if not self.migrations_path.exists():
            return []
        return sorted(self.migrations_path.glob("*.py"))

    def _load_module(self, file_path: Path):
        spec = importlib.util.spec_from_file_location(file_path.stem, str(file_path))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def get_ran(self) -> dict[str, int]:
        self.ensure_repository()
        rows = self.connection.select("SELECT migration, batch FROM migrations ORDER BY id ASC")
        return {row["migration"]: int(row["batch"]) for row in rows}

    def get_next_batch_number(self) -> int:
        self.ensure_repository()
        rows = self.connection.select("SELECT MAX(batch) AS max_batch FROM migrations")
        max_batch = rows[0]["max_batch"] if rows and rows[0]["max_batch"] is not None else 0
        return int(max_batch) + 1

    def run(self) -> list[str]:
        """Run all pending migrations under the next batch number."""
        self.ensure_repository()
        ran_map = self.get_ran()
        batch = self.get_next_batch_number()
        executed: list[str] = []

        for file_path in self._get_migration_files():
            name = file_path.stem
            if name in ran_map:
                continue

            module = self._load_module(file_path)
            if hasattr(module, "up"):
                module.up()

            self.connection.execute(
                "INSERT INTO migrations (migration, batch) VALUES (?, ?)",
                [name, batch],
            )
            executed.append(name)

        return executed

    def rollback(self, step: int | None = None) -> list[str]:
        """Rollback the last batch of migrations, or the last `step` migrations."""
        self.ensure_repository()

        if step is not None:
            if step <= 0:
                return []
            rows = self.connection.select(
                "SELECT id, migration FROM migrations ORDER BY id DESC LIMIT ?",
                [int(step)],
            )
        else:
            batch_rows = self.connection.select("SELECT MAX(batch) AS last_batch FROM migrations")
            last_batch = batch_rows[0]["last_batch"] if batch_rows else None
            if last_batch is None:
                return []
            rows = self.connection.select(
                "SELECT id, migration FROM migrations WHERE batch = ? ORDER BY id DESC",
                [int(last_batch)],
            )

        rolled_back: list[str] = []
        for row in rows:
            name = row["migration"]
            file_path = self.migrations_path / f"{name}.py"
            if file_path.exists():
                module = self._load_module(file_path)
                if hasattr(module, "down"):
                    module.down()

            self.connection.execute("DELETE FROM migrations WHERE id = ?", [row["id"]])
            rolled_back.append(name)

        return rolled_back

    def reset(self) -> list[str]:
        """Rollback all applied migrations in reverse order."""
        self.ensure_repository()
        rows = self.connection.select("SELECT id, migration FROM migrations ORDER BY id DESC")
        if not rows:
            return []
        return self.rollback(step=len(rows))

    def fresh(self) -> list[str]:
        """Drop all tables in the database and re-run all migrations from scratch."""
        Schema.drop_all_tables()
        return self.run()

    def status(self) -> list[dict]:
        """Return status metadata for every migration file."""
        ran_map = self.get_ran()
        items: list[dict] = []
        for file_path in self._get_migration_files():
            name = file_path.stem
            if name in ran_map:
                items.append({"migration": name, "ran": True, "batch": ran_map[name]})
            else:
                items.append({"migration": name, "ran": False, "batch": None})
        return items