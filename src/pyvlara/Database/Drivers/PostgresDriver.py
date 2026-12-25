import re
from pyvlara.Database.Drivers.BaseDriver import DatabaseDriver, SchemaGrammar


class PostgresGrammar(SchemaGrammar):
    """PostgreSQL schema grammar."""

    TYPE_MAP = {
        "id": "BIGSERIAL",
        "foreign_id": "BIGINT",
        "integer": "INTEGER",
        "boolean": "BOOLEAN",
        "float": "DOUBLE PRECISION",
        "text": "TEXT",
        "json": "JSONB",
        "date": "DATE",
        "datetime": "TIMESTAMP",
    }

    def autoincrement_keyword(self) -> str:
        # PostgreSQL uses BIGSERIAL/SERIAL type instead of an AUTOINCREMENT keyword.
        return ""

    def compile_type(self, col) -> str:
        if col.column_type == "string":
            return f"VARCHAR({col.length or 255})"
        if col.column_type in self.TYPE_MAP:
            return self.TYPE_MAP[col.column_type]
        return col.sql_type

    def compile_default(self, col) -> str:
        if isinstance(col._default, bool):
            return f"DEFAULT {'TRUE' if col._default else 'FALSE'}"
        return super().compile_default(col)

    def has_table(self, driver: DatabaseDriver, table: str) -> bool:
        rows = driver.select(
            "SELECT tablename AS name FROM pg_tables "
            "WHERE schemaname = current_schema() AND tablename = ?",
            [table],
        )
        return len(rows) > 0

    def has_column(self, driver: DatabaseDriver, table: str, column: str) -> bool:
        rows = driver.select(
            "SELECT column_name AS name FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = ? AND column_name = ?",
            [table, column],
        )
        return len(rows) > 0

    def drop_all_tables(self, driver: DatabaseDriver) -> list[str]:
        rows = driver.select(
            "SELECT tablename AS name FROM pg_tables WHERE schemaname = current_schema()"
        )
        dropped: list[str] = []
        for row in rows:
            table_name = row["name"]
            driver.statement(f"DROP TABLE IF EXISTS {self.wrap(table_name)} CASCADE;")
            dropped.append(table_name)
        return dropped


class PostgresDriver(DatabaseDriver):
    """PostgreSQL database driver supporting psycopg (v3) and psycopg2."""

    driver_name = "pgsql"
    placeholder = "%s"

    def __init__(self, config: dict):
        super().__init__(config)
        self.grammar = PostgresGrammar()
        self._backend = None

    def _is_connected(self) -> bool:
        if self._conn is None:
            return False
        closed = getattr(self._conn, "closed", False)
        return not bool(closed)

    def connect(self):
        host = str(self.config.get("host", "127.0.0.1"))
        port = int(self.config.get("port", 5432))
        database = self.config.get("database") or self.config.get("dbname") or "pyvlara"
        user = self.config.get("username") or self.config.get("user") or "postgres"
        password = self.config.get("password") or ""
        schema = self.config.get("schema")

        conn = None
        try:
            import psycopg
            from psycopg.rows import dict_row

            self._backend = "psycopg"
            conn = psycopg.connect(
                host=host,
                port=port,
                dbname=database,
                user=user,
                password=password,
                row_factory=dict_row,
                autocommit=False,
            )
        except ImportError:
            pass

        if conn is None:
            try:
                import psycopg2
                import psycopg2.extras

                self._backend = "psycopg2"
                conn = psycopg2.connect(
                    host=host,
                    port=port,
                    dbname=database,
                    user=user,
                    password=password,
                    cursor_factory=psycopg2.extras.RealDictCursor,
                )
                conn.autocommit = False
            except ImportError:
                raise ImportError(
                    "PostgreSQL driver requires 'psycopg' or 'psycopg2'. "
                    "Install one with: pip install psycopg[binary]"
                )

        if schema and schema != "public":
            cur = conn.cursor()
            cur.execute(f"SET search_path TO {self.grammar.wrap(str(schema))}")
            conn.commit()
            cur.close()

        return conn

    def insert(
        self,
        sql: str,
        bindings: list | tuple = (),
        returning: str | None = None,
    ) -> int | str:
        conn = self._ensure_connected()
        target_sql = sql.rstrip().rstrip(";")
        has_returning = bool(re.search(r"\bRETURNING\b", target_sql, flags=re.IGNORECASE))

        if not has_returning:
            if returning:
                target_sql = f"{target_sql} RETURNING {self.grammar.wrap(returning)}"
            else:
                target_sql = f"{target_sql} RETURNING *"

        prepared_sql, params = self._prepare_sql(target_sql, bindings)
        cursor = conn.cursor()
        try:
            if params is None:
                cursor.execute(prepared_sql)
            else:
                cursor.execute(prepared_sql, params)

            row = cursor.fetchone()
            self._auto_commit(conn)
            if not row:
                return 0

            row_dict = self._rows_to_dicts(cursor, [row])[0]
            if returning and returning in row_dict and row_dict[returning] is not None:
                return row_dict[returning]
            if "id" in row_dict and row_dict["id"] is not None:
                return row_dict["id"]
            first_val = next(iter(row_dict.values()), None)
            return first_val if first_val is not None else 0
        finally:
            cursor.close()

    def begin_transaction(self) -> None:
        self._ensure_connected()
        self._in_transaction = True
