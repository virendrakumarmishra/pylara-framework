# pyvlara-framework/src/pyvlara/Database/Schema.py
import importlib.util
from pathlib import Path
from typing import Callable
from pyvlara.Database.Drivers.SqliteDriver import SqliteGrammar


class ColumnDefinition:
    def __init__(
        self,
        name: str,
        sql_type: str,
        column_type: str | None = None,
        length: int | None = None,
    ):
        self.name = name
        self.sql_type = sql_type
        self.column_type = column_type
        self.length = length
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

    def to_sql(self, grammar=None) -> str:
        active_grammar = grammar or SqliteGrammar()
        return active_grammar.compile_column(self)


class Blueprint:
    def __init__(self, table: str, mode: str = "create"):
        self.table = table
        self.mode = mode  # "create" or "alter"
        self.columns: list[ColumnDefinition] = []
        self.dropped_columns: list[str] = []

    def id(self, name: str = "id") -> ColumnDefinition:
        col = ColumnDefinition(name, "INTEGER", column_type="id")
        col._primary = True
        col._autoincrement = True
        self.columns.append(col)
        return col

    def foreign_id(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "INTEGER", column_type="foreign_id")
        self.columns.append(col)
        return col

    def string(self, name: str, length: int = 255) -> ColumnDefinition:
        col = ColumnDefinition(
            name, f"VARCHAR({length})", column_type="string", length=length
        )
        self.columns.append(col)
        return col

    def text(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "TEXT", column_type="text")
        self.columns.append(col)
        return col

    def integer(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "INTEGER", column_type="integer")
        self.columns.append(col)
        return col

    def boolean(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "INTEGER", column_type="boolean")
        self.columns.append(col)
        return col

    def float(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "REAL", column_type="float")
        self.columns.append(col)
        return col

    def date(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "DATE", column_type="date")
        self.columns.append(col)
        return col

    def datetime(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "DATETIME", column_type="datetime")
        self.columns.append(col)
        return col

    def json(self, name: str) -> ColumnDefinition:
        col = ColumnDefinition(name, "TEXT", column_type="json")
        self.columns.append(col)
        return col

    def timestamps(self) -> None:
        self.string("created_at").nullable()
        self.string("updated_at").nullable()

    def drop_column(self, *names: str) -> None:
        self.dropped_columns.extend(names)

    def to_sql(self, grammar=None) -> str:
        active_grammar = grammar or SqliteGrammar()
        return active_grammar.compile_create(self)

    def to_alter_statements(self, grammar=None) -> list[str]:
        active_grammar = grammar or SqliteGrammar()
        return active_grammar.compile_alter(self)


class Schema:
    _connection = None

    @classmethod
    def set_connection(cls, connection) -> None:
        cls._connection = connection

    @classmethod
    def _conn(cls):
        if cls._connection is None:
            from pyvlara.Database.Connection import Connection
            from pyvlara.Support.helpers import app

            cls._connection = app(Connection)
        return cls._connection

    @classmethod
    def _grammar(cls):
        conn = cls._conn()
        return getattr(conn, "grammar", None) or SqliteGrammar()

    @classmethod
    def create(cls, table: str, callback: Callable[[Blueprint], None]) -> None:
        blueprint = Blueprint(table, mode="create")
        callback(blueprint)
        cls._conn().statement(blueprint.to_sql(cls._grammar()))

    @classmethod
    def table(cls, table: str, callback: Callable[[Blueprint], None]) -> None:
        blueprint = Blueprint(table, mode="alter")
        callback(blueprint)
        for sql in blueprint.to_alter_statements(cls._grammar()):
            cls._conn().statement(sql)

    @classmethod
    def rename(cls, from_table: str, to_table: str) -> None:
        cls._conn().statement(cls._grammar().compile_rename(from_table, to_table))

    @classmethod
    def drop(cls, table: str) -> None:
        cls._conn().statement(cls._grammar().compile_drop(table, if_exists=False))

    @classmethod
    def drop_if_exists(cls, table: str) -> None:
        cls._conn().statement(cls._grammar().compile_drop(table, if_exists=True))

    @classmethod
    def has_table(cls, table: str) -> bool:
        conn = cls._conn()
        driver = getattr(conn, "driver", conn)
        return cls._grammar().has_table(driver, table)

    @classmethod
    def has_column(cls, table: str, column: str) -> bool:
        conn = cls._conn()
        driver = getattr(conn, "driver", conn)
        return cls._grammar().has_column(driver, table, column)

    @classmethod
    def drop_all_tables(cls) -> list[str]:
        conn = cls._conn()
        driver = getattr(conn, "driver", conn)
        return cls._grammar().drop_all_tables(driver)


class Migrator:
    def __init__(self, connection, migrations_path: Path):
        self.connection = connection
        self.migrations_path = Path(migrations_path)
        Schema.set_connection(connection)

    def ensure_repository(self) -> None:
        Schema.set_connection(self.connection)
        if not Schema.has_table("migrations"):
            def build(table: Blueprint):
                table.id()
                table.string("migration")
                table.integer("batch").default(1)

            Schema.create("migrations", build)
        elif not Schema.has_column("migrations", "batch"):
            def alter(table: Blueprint):
                table.integer("batch").default(1)

            Schema.table("migrations", alter)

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

            self.connection.statement(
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

            self.connection.statement("DELETE FROM migrations WHERE id = ?", [row["id"]])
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
        Schema.set_connection(self.connection)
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
