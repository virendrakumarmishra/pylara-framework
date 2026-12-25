from pyvlara.Database.Connection import Connection
from pyvlara.Support.helpers import app


class RelationList(list):
    """A list of related models that also supports .attach(), .detach(), .sync(), and .toggle()."""

    def __init__(self, items: list, relation: "BelongsToMany"):
        super().__init__(items)
        self._relation = relation

    def attach(self, ids) -> None:
        self._relation.attach(ids)

    def detach(self, ids=None) -> int:
        return self._relation.detach(ids)

    def sync(self, ids) -> dict:
        return self._relation.sync(ids)

    def toggle(self, ids) -> dict:
        return self._relation.toggle(ids)


class BelongsToMany:
    def __init__(
        self,
        parent,
        related_cls,
        table: str,
        foreign_pivot_key: str,
        related_pivot_key: str,
        parent_key: str = "id",
        related_key: str = "id",
        relation_name: str | None = None,
    ):
        self.parent = parent
        self.related_cls = related_cls
        self.table = table
        self.foreign_pivot_key = foreign_pivot_key
        self.related_pivot_key = related_pivot_key
        self.parent_key = parent_key
        self.related_key = related_key
        self.relation_name = relation_name

    def _parent_id(self):
        return self.parent._attributes.get(self.parent_key)

    def _clear_cache(self) -> None:
        if self.relation_name and hasattr(self.parent, "_relations"):
            self.parent._relations.pop(self.relation_name, None)

    def _normalize_ids(self, ids) -> list:
        if ids is None:
            return []
        items = list(ids) if isinstance(ids, (list, tuple, set)) else [ids]

        normalized = []
        for item in items:
            if hasattr(item, self.related_key):
                normalized.append(getattr(item, self.related_key))
            elif isinstance(item, dict) and self.related_key in item:
                normalized.append(item[self.related_key])
            else:
                normalized.append(item)
        return normalized

    def get(self) -> RelationList:
        parent_id = self._parent_id()
        if parent_id is None:
            return RelationList([], self)

        conn = app(Connection)
        related_table = self.related_cls.get_table()
        sql = (
            f"SELECT {related_table}.* FROM {related_table} "
            f"INNER JOIN {self.table} "
            f"ON {related_table}.{self.related_key} = {self.table}.{self.related_pivot_key} "
            f"WHERE {self.table}.{self.foreign_pivot_key} = ?"
        )
        rows = conn.select(sql, [parent_id])
        items = [self.related_cls.hydrate(row) for row in rows]
        return RelationList(items, self)

    def attach(self, ids) -> None:
        """Attach one or more related model IDs (or instances) in the pivot table."""
        parent_id = self._parent_id()
        if parent_id is None:
            raise ValueError("Cannot attach relations on an unsaved model.")

        target_ids = self._normalize_ids(ids)
        if not target_ids:
            return

        conn = app(Connection)
        existing_rows = conn.select(
            f"SELECT {self.related_pivot_key} FROM {self.table} WHERE {self.foreign_pivot_key} = ?",
            [parent_id],
        )
        existing_ids = {row[self.related_pivot_key] for row in existing_rows}

        for rel_id in target_ids:
            if rel_id not in existing_ids:
                conn.insert(
                    f"INSERT INTO {self.table} ({self.foreign_pivot_key}, {self.related_pivot_key}) VALUES (?, ?)",
                    [parent_id, rel_id],
                )
                existing_ids.add(rel_id)

        self._clear_cache()

    def detach(self, ids=None) -> int:
        """Detach specific IDs, or all related IDs if ids is None."""
        parent_id = self._parent_id()
        if parent_id is None:
            return 0

        conn = app(Connection)
        if ids is None:
            affected = conn.statement(
                f"DELETE FROM {self.table} WHERE {self.foreign_pivot_key} = ?",
                [parent_id],
            )
            self._clear_cache()
            return affected

        target_ids = self._normalize_ids(ids)
        if not target_ids:
            return 0

        placeholders = ", ".join(["?"] * len(target_ids))
        sql = (
            f"DELETE FROM {self.table} "
            f"WHERE {self.foreign_pivot_key} = ? "
            f"AND {self.related_pivot_key} IN ({placeholders})"
        )
        affected = conn.statement(sql, [parent_id] + target_ids)
        self._clear_cache()
        return affected

    def sync(self, ids) -> dict:
        """Sync the pivot table so only the given IDs remain attached."""
        parent_id = self._parent_id()
        if parent_id is None:
            raise ValueError("Cannot sync relations on an unsaved model.")

        target_ids = list(dict.fromkeys(self._normalize_ids(ids)))
        target_set = set(target_ids)

        conn = app(Connection)
        existing_rows = conn.select(
            f"SELECT {self.related_pivot_key} FROM {self.table} WHERE {self.foreign_pivot_key} = ?",
            [parent_id],
        )
        current_ids = [row[self.related_pivot_key] for row in existing_rows]
        current_set = set(current_ids)

        to_detach = [rid for rid in current_ids if rid not in target_set]
        to_attach = [rid for rid in target_ids if rid not in current_set]

        if to_detach:
            self.detach(to_detach)
        if to_attach:
            self.attach(to_attach)

        self._clear_cache()
        return {"attached": to_attach, "detached": to_detach}

    def toggle(self, ids) -> dict:
        """Attach IDs not currently attached, and detach IDs already attached."""
        parent_id = self._parent_id()
        if parent_id is None:
            raise ValueError("Cannot toggle relations on an unsaved model.")

        target_ids = list(dict.fromkeys(self._normalize_ids(ids)))
        conn = app(Connection)
        existing_rows = conn.select(
            f"SELECT {self.related_pivot_key} FROM {self.table} WHERE {self.foreign_pivot_key} = ?",
            [parent_id],
        )
        current_set = {row[self.related_pivot_key] for row in existing_rows}

        to_detach = [rid for rid in target_ids if rid in current_set]
        to_attach = [rid for rid in target_ids if rid not in current_set]

        if to_detach:
            self.detach(to_detach)
        if to_attach:
            self.attach(to_attach)

        self._clear_cache()
        return {"attached": to_attach, "detached": to_detach}