# pylara-framework/src/pylara/Database/Schema.py
import importlib.util
from pathlib import Path
from pylara.Database.Connection import Connection


class ColumnDefinition:
    def __init__(self, name: str, col_type: str):
        self.name = name
        self.col_type = col_type
        self._nullable = False
        self._unique = False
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
        parts = [self.name, self.col_type]
        if not self._nullable:
            parts.append("NOT NULL")
        if self._unique:
            parts.append("UNIQUE")
        if self._has_default:
            if isinstance(self._default, bool):
                parts.append(f"DEFAULT {1 if self._default else 0}")
            elif isinstance(self._default, (int, float)):
                parts.append(f"DEFAULT {self._default}")
            elif self._default is None:
                parts.append("DEFAULT NULL")
            else:
                parts.append(f"DEFAULT '{self._default}'")
        return " ".join(parts)


class Blueprint:
    def __init__(self, table: str):
        self.table = table
        self.columns: list[str | ColumnDefinition] = []

    def id(self, name: str = "id") -> None:
        self.columns.append(f"{name} INTEGER PRIMARY KEY AUTOINCREMENT")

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

    def timestamps(self) -> None:
        self.string("created_at").nullable()
        self.string("updated_at").nullable()

    def to_create_sql(self) -> str:
        col_sql = [
            col.to_sql() if isinstance(col, ColumnDefinition) else col
            for col in self.columns
        ]
        return f"CREATE TABLE IF NOT EXISTS {self.table} (\n  " + ",\n  ".join(col_sql) + "\n)"


class Schema:
    @staticmethod
    def _conn() -> Connection:
        from pylara.Support.helpers import app

        return app(Connection)

    @classmethod
    def create(cls, table: str, callback) -> None:
        blueprint = Blueprint(table)
        callback(blueprint)
        cls._conn().statement(blueprint.to_create_sql())

    @classmethod
    def drop_if_exists(cls, table: str) -> None:
        cls._conn().statement(f"DROP TABLE IF EXISTS {table}")


class Migrator:
    def __init__(self, connection: Connection, migrations_path: Path):
        self.connection = connection
        self.migrations_path = Path(migrations_path)

    def _ensure_migrations_table(self) -> None:
        self.connection.statement(
            """
            CREATE TABLE IF NOT EXISTS migrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                migration VARCHAR(255) NOT NULL,
                batch INTEGER NOT NULL
            )
            """
        )

    def _get_ran_migrations(self) -> set[str]:
        rows = self.connection.select("SELECT migration FROM migrations")
        return {row["migration"] for row in rows}

    def run(self) -> list[str]:
        """Run all pending migrations in chronological filename order."""
        self._ensure_migrations_table()
        ran = self._get_ran_migrations()

        if not self.migrations_path.exists():
            return []

        files = sorted(
            f for f in self.migrations_path.glob("*.py") if not f.name.startswith("_")
        )
        pending = [f for f in files if f.stem not in ran]
        if not pending:
            return []

        batch_row = self.connection.select("SELECT MAX(batch) AS max_batch FROM migrations")
        next_batch = (batch_row[0]["max_batch"] or 0) + 1

        executed = []
        for file_path in pending:
            spec = importlib.util.spec_from_file_location(file_path.stem, str(file_path))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if hasattr(module, "up"):
                module.up()
                self.connection.insert(
                    "INSERT INTO migrations (migration, batch) VALUES (?, ?)",
                    [file_path.stem, next_batch],
                )
                executed.append(file_path.stem)

        return executed