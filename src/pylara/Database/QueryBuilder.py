# pylara-framework/src/pylara/Database/QueryBuilder.py
from pylara.Database.Connection import Connection


class QueryBuilder:
    def __init__(self, connection: Connection, table: str, model_cls=None):
        self.connection = connection
        self.table = table
        self.model_cls = model_cls
        self._columns = ["*"]
        self._wheres: list[tuple[str, str, object]] = []
        self._orders: list[tuple[str, str]] = []
        self._limit: int | None = None
        self._eager_loads: list[str] = []

    def select(self, *columns: str) -> "QueryBuilder":
        if columns:
            self._columns = list(columns)
        return self

    def where(self, column: str, operator_or_value, value=None) -> "QueryBuilder":
        """Support both where('id', 1) and where('age', '>=', 18) just like Laravel."""
        if value is None:
            operator = "="
            val = operator_or_value
        else:
            operator = operator_or_value
            val = value
        self._wheres.append((column, operator, val))
        return self

    def order_by(self, column: str, direction: str = "ASC") -> "QueryBuilder":
        dir_upper = direction.upper() if direction.upper() in ("ASC", "DESC") else "ASC"
        self._orders.append((column, dir_upper))
        return self

    def limit(self, count: int) -> "QueryBuilder":
        self._limit = int(count)
        return self

    def _build_where_clause(self) -> tuple[str, list]:
        if not self._wheres:
            return "", []
        clauses = []
        bindings = []
        for col, op, val in self._wheres:
            clauses.append(f"{col} {op} ?")
            bindings.append(val)
        return " WHERE " + " AND ".join(clauses), bindings

    def get(self) -> list:
        cols = ", ".join(self._columns)
        sql = f"SELECT {cols} FROM {self.table}"
        where_sql, bindings = self._build_where_clause()
        sql += where_sql

        if self._orders:
            order_parts = [f"{col} {direction}" for col, direction in self._orders]
            sql += " ORDER BY " + ", ".join(order_parts)

        if self._limit is not None:
            sql += f" LIMIT {self._limit}"

        rows = self.connection.select(sql, bindings)
        if self.model_cls:
            results = []
            for row in rows:
                instance = self.model_cls.hydrate(row)
                if self._eager_loads:
                    instance.load(*self._eager_loads)
                results.append(instance)
            return results
        return rows

    def first(self):
        results = self.limit(1).get()
        return results[0] if results else None

    def find(self, record_id, primary_key: str = "id"):
        return self.where(primary_key, record_id).first()

    def insert(self, data: dict) -> int:
        columns = ", ".join(data.keys())
        placeholders = ", ".join(["?"] * len(data))
        sql = f"INSERT INTO {self.table} ({columns}) VALUES ({placeholders})"
        return self.connection.insert(sql, list(data.values()))

    def update(self, data: dict) -> int:
        set_clause = ", ".join([f"{col} = ?" for col in data.keys()])
        where_sql, where_bindings = self._build_where_clause()
        sql = f"UPDATE {self.table} SET {set_clause}{where_sql}"
        return self.connection.statement(sql, list(data.values()) + where_bindings)

    def delete(self) -> int:
        where_sql, where_bindings = self._build_where_clause()
        sql = f"DELETE FROM {self.table}{where_sql}"
        return self.connection.statement(sql, where_bindings)

    def with_(self, *relations: str) -> "QueryBuilder":
        self._eager_loads.extend(relations)
        return self