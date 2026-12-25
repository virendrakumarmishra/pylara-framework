# pyvlara-framework/src/pyvlara/Database/Connection.py
from pathlib import Path
from pyvlara.Database.Drivers import (
    DatabaseDriver,
    MySqlDriver,
    PostgresDriver,
    SchemaGrammar,
    SqliteDriver,
)


class Connection:
    """Unified database connection delegating to pluggable dialect drivers."""

    _drivers: dict[str, type[DatabaseDriver]] = {
        "sqlite": SqliteDriver,
        "mysql": MySqlDriver,
        "pgsql": PostgresDriver,
        "postgres": PostgresDriver,
        "postgresql": PostgresDriver,
    }

    def __init__(self, config: str | Path | dict):
        if isinstance(config, (str, Path)):
            normalized = {"driver": "sqlite", "database": str(config)}
        elif isinstance(config, dict):
            normalized = dict(config)
        else:
            raise TypeError("Connection config must be a dict, str, or Path.")

        driver_name = str(normalized.get("driver", "sqlite")).lower()
        driver_cls = self._drivers.get(driver_name)
        if driver_cls is None:
            supported = ", ".join(sorted(self._drivers.keys()))
            raise ValueError(
                f"Unsupported database driver [{driver_name}]. Supported drivers: {supported}"
            )

        self.config = normalized
        self.driver: DatabaseDriver = driver_cls(normalized)

    @classmethod
    def register_driver(cls, name: str, driver_cls: type[DatabaseDriver]) -> None:
        """Register a custom DatabaseDriver class for future database backends."""
        if not issubclass(driver_cls, DatabaseDriver):
            raise TypeError("Custom driver must inherit from DatabaseDriver.")
        cls._drivers[name.lower()] = driver_cls

    @classmethod
    def supported_drivers(cls) -> list[str]:
        return sorted(cls._drivers.keys())

    @classmethod
    def from_config(cls, config: dict) -> "Connection":
        return cls(config)

    @property
    def driver_name(self) -> str:
        return self.driver.driver_name

    @property
    def grammar(self) -> SchemaGrammar:
        return self.driver.grammar

    @property
    def raw_connection(self):
        return self.driver.raw_connection

    @property
    def _conn(self):
        return self.driver.raw_connection

    def select(self, sql: str, bindings: list | tuple = ()) -> list[dict]:
        """Execute a SELECT query and return rows as dictionaries."""
        return self.driver.select(sql, bindings)

    def insert(
        self,
        sql: str,
        bindings: list | tuple = (),
        returning: str | None = None,
    ) -> int | str:
        """Execute an INSERT query and return the newly inserted row ID."""
        return self.driver.insert(sql, bindings, returning=returning)

    def statement(self, sql: str, bindings: list | tuple = ()) -> int:
        """Execute an UPDATE, DELETE, or DDL statement and return affected row count."""
        return self.driver.statement(sql, bindings)

    def execute(self, sql: str, params: list | tuple = ()):
        return self.driver.execute(sql, params)

    def begin_transaction(self) -> None:
        self.driver.begin_transaction()

    def commit(self) -> None:
        self.driver.commit()

    def rollback(self) -> None:
        self.driver.rollback()

    def transaction(self):
        return self.driver.transaction()

    def close(self) -> None:
        self.driver.close()
