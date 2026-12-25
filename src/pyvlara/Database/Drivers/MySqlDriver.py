from pyvlara.Database.Drivers.BaseDriver import DatabaseDriver, SchemaGrammar


class MySqlGrammar(SchemaGrammar):
    """MySQL / MariaDB schema grammar."""

    TYPE_MAP = {
        "id": "BIGINT UNSIGNED",
        "foreign_id": "BIGINT UNSIGNED",
        "integer": "INT",
        "boolean": "TINYINT(1)",
        "float": "DOUBLE",
        "text": "TEXT",
        "json": "JSON",
        "date": "DATE",
        "datetime": "DATETIME",
    }

    def wrap(self, identifier: str) -> str:
        escaped = identifier.replace("`", "``")
        return f"`{escaped}`"

    def autoincrement_keyword(self) -> str:
        return "AUTO_INCREMENT"

    def compile_type(self, col) -> str:
        if col.column_type == "string":
            return f"VARCHAR({col.length or 255})"
        if col.column_type in self.TYPE_MAP:
            return self.TYPE_MAP[col.column_type]
        return col.sql_type

    def compile_column(self, col) -> str:
        parts = [self.wrap(col.name), self.compile_type(col)]
        if col._autoincrement or (not col._nullable and not col._primary):
            parts.append("NOT NULL")
        if col._autoincrement:
            parts.append(self.autoincrement_keyword())
        if col._primary:
            parts.append("PRIMARY KEY")
        if col._unique:
            parts.append("UNIQUE")
        if col._has_default:
            parts.append(self.compile_default(col))
        return " ".join(parts)

    def compile_rename(self, from_table: str, to_table: str) -> str:
        return f"RENAME TABLE {self.wrap(from_table)} TO {self.wrap(to_table)};"

    def has_table(self, driver: DatabaseDriver, table: str) -> bool:
        rows = driver.select(
            "SELECT TABLE_NAME AS name FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_name = ?",
            [table],
        )
        return len(rows) > 0

    def has_column(self, driver: DatabaseDriver, table: str, column: str) -> bool:
        rows = driver.select(
            "SELECT COLUMN_NAME AS name FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = ? AND column_name = ?",
            [table, column],
        )
        return len(rows) > 0

    def drop_all_tables(self, driver: DatabaseDriver) -> list[str]:
        rows = driver.select(
            "SELECT TABLE_NAME AS name FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'"
        )
        dropped: list[str] = []
        driver.statement("SET FOREIGN_KEY_CHECKS = 0;")
        try:
            for row in rows:
                table_name = row["name"]
                driver.statement(f"DROP TABLE IF EXISTS {self.wrap(table_name)};")
                dropped.append(table_name)
        finally:
            driver.statement("SET FOREIGN_KEY_CHECKS = 1;")
        return dropped


class MySqlDriver(DatabaseDriver):
    """MySQL database driver supporting PyMySQL and mysql-connector-python."""

    driver_name = "mysql"
    placeholder = "%s"

    def __init__(self, config: dict):
        super().__init__(config)
        self.grammar = MySqlGrammar()
        self._backend = None

    def _is_connected(self) -> bool:
        if self._conn is None:
            return False
        if self._backend == "pymysql":
            return getattr(self._conn, "open", True)
        if self._backend == "mysql.connector":
            return self._conn.is_connected()
        return True

    def connect(self):
        host = str(self.config.get("host", "127.0.0.1"))
        port = int(self.config.get("port", 3306))
        database = self.config.get("database", "pyvlara")
        user = self.config.get("username") or self.config.get("user") or "root"
        password = self.config.get("password") or ""
        charset = self.config.get("charset", "utf8mb4")

        try:
            import pymysql
            import pymysql.cursors

            self._backend = "pymysql"
            return pymysql.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                database=database,
                charset=charset,
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=False,
            )
        except ImportError:
            pass

        try:
            import mysql.connector

            self._backend = "mysql.connector"
            return mysql.connector.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                database=database,
                charset=charset,
                autocommit=False,
            )
        except ImportError:
            raise ImportError(
                "MySQL driver requires 'pymysql' or 'mysql-connector-python'. "
                "Install one with: pip install pymysql"
            )

    def begin_transaction(self) -> None:
        conn = self._ensure_connected()
        if hasattr(conn, "begin"):
            conn.begin()
        elif hasattr(conn, "start_transaction"):
            conn.start_transaction()
        self._in_transaction = True
