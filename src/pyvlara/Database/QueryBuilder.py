# pyvlara-framework/src/pyvlara/Database/QueryBuilder.py
from pyvlara.Database.Connection import Connection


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
        self._offset: int | None = None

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

    def get(self):
        from pyvlara.Support.Collection import Collection

        cols = ", ".join(self._columns)
        sql = f"SELECT {cols} FROM {self.table}"
        where_sql, bindings = self._build_where_clause()
        sql += where_sql

        if self._orders:
            order_parts = [f"{col} {direction}" for col, direction in self._orders]
            sql += " ORDER BY " + ", ".join(order_parts)

        if self._limit is not None:
            sql += f" LIMIT {self._limit}"

        if self._offset is not None:
            sql += f" OFFSET {self._offset}"

        rows = self.connection.select(sql, bindings)
        if self.model_cls:
            results = []
            for row in rows:
                instance = self.model_cls.hydrate(row)
                if self._eager_loads:
                    instance.load(*self._eager_loads)
                results.append(instance)
            return Collection(results)
        return Collection(rows)

    def first(self):
        results = self.limit(1).get()
        return results[0] if results else None

    def find(self, record_id, primary_key: str = "id"):
        return self.where(primary_key, record_id).first()

    def insert(self, data: dict, returning: str | None = None) -> int | str:
        """Insert a row and return its generated primary key (pass `returning` for raw non-`id` PKs on Postgres)."""
        columns = ", ".join(data.keys())
        placeholders = ", ".join(["?"] * len(data))
        sql = f"INSERT INTO {self.table} ({columns}) VALUES ({placeholders})"
        pk = returning or (self.model_cls.primary_key if self.model_cls else None)
        return self.connection.insert(sql, list(data.values()), returning=pk)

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

    # Pagination logic
    def offset(self, count: int) -> "QueryBuilder":
        self._offset = int(count)
        return self

    def count(self) -> int:
        where_sql, bindings = self._build_where_clause()
        sql = f"SELECT COUNT(*) AS aggregate FROM {self.table}{where_sql}"
        rows = self.connection.select(sql, bindings)
        return int(rows[0]["aggregate"]) if rows else 0

    def paginate(self, per_page: int = 15, page: int | None = None, page_name: str = "page"):
        from pyvlara.Database.Paginator import Paginator
        from pyvlara.Http.Request import Request
        from pyvlara.Support.helpers import app

        if page is None:
            raw_page = 1
            try:
                req = app(Request)
                if hasattr(req, "query") and isinstance(req.query, dict) and page_name in req.query:
                    raw_page = req.query[page_name]
                elif hasattr(req, "input"):
                    raw_page = req.input(page_name, 1)
                elif hasattr(req, "get"):
                    raw_page = req.get(page_name, 1)
            except Exception:
                raw_page = 1

            try:
                page = int(raw_page)
            except (TypeError, ValueError):
                page = 1

        page = max(1, int(page))
        per_page = max(1, int(per_page))
        total = self.count()
        offset = (page - 1) * per_page

        items = self.limit(per_page).offset(offset).get()
        return Paginator(items=items, total=total, per_page=per_page, current_page=page)