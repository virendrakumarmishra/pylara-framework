from abc import ABC, abstractmethod
from contextlib import contextmanager


def rewrite_placeholders(sql: str, placeholder: str) -> str:
    """Convert `?` bind placeholders to the driver's native placeholder outside string literals."""
    if placeholder == "?":
        return sql

    out: list[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    in_backtick = False

    while i < n:
        ch = sql[i]

        if in_single:
            out.append("%%" if ch == "%" and placeholder == "%s" else ch)
            if ch == "'" and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            if ch == "\\" and i + 1 < n:
                nxt = sql[i + 1]
                out.append("%%" if nxt == "%" and placeholder == "%s" else nxt)
                i += 2
                continue
            if ch == "'":
                in_single = False
            i += 1
            continue

        if in_double:
            out.append("%%" if ch == "%" and placeholder == "%s" else ch)
            if ch == '"' and i + 1 < n and sql[i + 1] == '"':
                out.append('"')
                i += 2
                continue
            if ch == '"':
                in_double = False
            i += 1
            continue

        if in_backtick:
            out.append("%%" if ch == "%" and placeholder == "%s" else ch)
            if ch == "`":
                in_backtick = False
            i += 1
            continue

        if ch == "'":
            in_single = True
            out.append(ch)
        elif ch == '"':
            in_double = True
            out.append(ch)
        elif ch == "`":
            in_backtick = True
            out.append(ch)
        elif ch == "?":
            out.append(placeholder)
        elif ch == "%" and placeholder == "%s":
            out.append("%%")
        else:
            out.append(ch)
        i += 1

    return "".join(out)


class SchemaGrammar(ABC):
    """Base SQL schema grammar responsible for dialect-specific DDL and metadata queries."""

    def wrap(self, identifier: str) -> str:
        escaped = identifier.replace('"', '""')
        return f'"{escaped}"'

    def compile_type(self, col) -> str:
        return col.sql_type

    def compile_default(self, col) -> str:
        if col._default is None:
            return "DEFAULT NULL"
        if isinstance(col._default, bool):
            return f"DEFAULT {1 if col._default else 0}"
        if isinstance(col._default, (int, float)):
            return f"DEFAULT {col._default}"
        escaped = str(col._default).replace("'", "''")
        return f"DEFAULT '{escaped}'"

    def compile_column(self, col) -> str:
        parts = [self.wrap(col.name), self.compile_type(col)]
        if col._primary:
            parts.append("PRIMARY KEY")
        if col._autoincrement:
            parts.append(self.autoincrement_keyword())
        if not col._nullable and not col._primary:
            parts.append("NOT NULL")
        if col._unique:
            parts.append("UNIQUE")
        if col._has_default:
            parts.append(self.compile_default(col))
        return " ".join(part for part in parts if part)

    def autoincrement_keyword(self) -> str:
        return "AUTOINCREMENT"

    def compile_create(self, blueprint) -> str:
        cols_sql = ",\n    ".join(self.compile_column(col) for col in blueprint.columns)
        return f"CREATE TABLE IF NOT EXISTS {self.wrap(blueprint.table)} (\n    {cols_sql}\n);"

    def compile_alter(self, blueprint) -> list[str]:
        statements: list[str] = []
        table = self.wrap(blueprint.table)
        for col in blueprint.columns:
            statements.append(f"ALTER TABLE {table} ADD COLUMN {self.compile_column(col)};")
        for col_name in blueprint.dropped_columns:
            statements.append(f"ALTER TABLE {table} DROP COLUMN {self.wrap(col_name)};")
        return statements

    def compile_rename(self, from_table: str, to_table: str) -> str:
        return f"ALTER TABLE {self.wrap(from_table)} RENAME TO {self.wrap(to_table)};"

    def compile_drop(self, table: str, if_exists: bool = False) -> str:
        clause = "DROP TABLE IF EXISTS" if if_exists else "DROP TABLE"
        return f"{clause} {self.wrap(table)};"

    @abstractmethod
    def has_table(self, driver: "DatabaseDriver", table: str) -> bool:
        pass

    @abstractmethod
    def has_column(self, driver: "DatabaseDriver", table: str, column: str) -> bool:
        pass

    @abstractmethod
    def drop_all_tables(self, driver: "DatabaseDriver") -> list[str]:
        pass


class DatabaseDriver(ABC):
    """Abstract base class for database drivers (SQLite, MySQL, PostgreSQL, etc.)."""

    driver_name: str = ""
    placeholder: str = "?"
    grammar: SchemaGrammar

    def __init__(self, config: dict):
        self.config = dict(config)
        self._conn = None
        self._in_transaction = False

    @property
    def raw_connection(self):
        return self._ensure_connected()

    @abstractmethod
    def connect(self):
        pass

    def _is_connected(self) -> bool:
        return self._conn is not None

    def _ensure_connected(self):
        if not self._is_connected():
            self._conn = self.connect()
        return self._conn

    def _prepare_sql(self, sql: str, bindings: list | tuple) -> tuple[str, tuple | None]:
        # Only rewrite placeholders and escape `%` when parameters are passed;
        # calling cursor.execute(sql) with no params skips DB-API `%` formatting.
        if not bindings:
            return sql, None
        return rewrite_placeholders(sql, self.placeholder), tuple(bindings)

    @staticmethod
    def _rows_to_dicts(cursor, rows) -> list[dict]:
        if not rows:
            return []
        first = rows[0]
        if isinstance(first, dict):
            return [dict(row) for row in rows]
        if hasattr(first, "keys"):
            return [dict(row) for row in rows]
        columns = [desc[0] for desc in (cursor.description or [])]
        return [dict(zip(columns, row)) for row in rows]

    def _auto_commit(self, conn) -> None:
        if not self._in_transaction:
            conn.commit()

    def select(self, sql: str, bindings: list | tuple = ()) -> list[dict]:
        conn = self._ensure_connected()
        prepared_sql, params = self._prepare_sql(sql, bindings)
        cursor = conn.cursor()
        try:
            if params is None:
                cursor.execute(prepared_sql)
            else:
                cursor.execute(prepared_sql, params)
            rows = cursor.fetchall()
            return self._rows_to_dicts(cursor, rows)
        finally:
            cursor.close()

    def insert(
        self,
        sql: str,
        bindings: list | tuple = (),
        returning: str | None = None,
    ) -> int | str:
        conn = self._ensure_connected()
        prepared_sql, params = self._prepare_sql(sql, bindings)
        cursor = conn.cursor()
        try:
            if params is None:
                cursor.execute(prepared_sql)
            else:
                cursor.execute(prepared_sql, params)
            self._auto_commit(conn)
            return int(cursor.lastrowid or 0)
        finally:
            cursor.close()

    def statement(self, sql: str, bindings: list | tuple = ()) -> int:
        conn = self._ensure_connected()
        prepared_sql, params = self._prepare_sql(sql, bindings)
        cursor = conn.cursor()
        try:
            if params is None:
                cursor.execute(prepared_sql)
            else:
                cursor.execute(prepared_sql, params)
            self._auto_commit(conn)
            return int(cursor.rowcount if cursor.rowcount is not None else 0)
        finally:
            cursor.close()

    def execute(self, sql: str, params: list | tuple = ()):
        """Execute a raw statement and return the cursor (caller owns closing it)."""
        conn = self._ensure_connected()
        prepared_sql, prepared_params = self._prepare_sql(sql, params)
        cursor = conn.cursor()
        try:
            if prepared_params is None:
                cursor.execute(prepared_sql)
            else:
                cursor.execute(prepared_sql, prepared_params)
            self._auto_commit(conn)
            return cursor
        except Exception:
            cursor.close()
            raise

    def begin_transaction(self) -> None:
        self._ensure_connected()
        self._in_transaction = True

    def commit(self) -> None:
        if self._conn is not None:
            self._conn.commit()
        self._in_transaction = False

    def rollback(self) -> None:
        if self._conn is not None:
            self._conn.rollback()
        self._in_transaction = False

    @contextmanager
    def transaction(self):
        self.begin_transaction()
        try:
            yield self
            self.commit()
        except Exception:
            self.rollback()
            raise

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None
        self._in_transaction = False
