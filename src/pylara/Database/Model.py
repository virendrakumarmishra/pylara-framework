# pylara-framework/src/pylara/Database/Model.py
from datetime import datetime, timezone
from pylara.Database.Connection import Connection
from pylara.Database.QueryBuilder import QueryBuilder


class ModelMeta(type):
    """Allow class-level query chaining like User.where(...) and User.all()."""

    def __getattr__(cls, name: str):
        query = cls.query()
        if hasattr(query, name):
            return getattr(query, name)
        raise AttributeError(f"Model '{cls.__name__}' has no attribute '{name}'")


class Model(metaclass=ModelMeta):
    table: str | None = None
    primary_key: str = "id"
    fillable: list[str] = []
    hidden: list[str] = []
    timestamps: bool = True

    def __init__(self, attributes: dict = None):
        object.__setattr__(self, "_attributes", {})
        object.__setattr__(self, "_original", {})
        object.__setattr__(self, "_exists", False)
        if attributes:
            self.fill(attributes)

    @classmethod
    def get_table(cls) -> str:
        if cls.table:
            return cls.table
        return cls.__name__.lower() + "s"

    @classmethod
    def query(cls) -> QueryBuilder:
        from pylara.Support.helpers import app

        conn = app(Connection)
        return QueryBuilder(conn, cls.get_table(), model_cls=cls)

    @classmethod
    def hydrate(cls, row: dict) -> "Model":
        instance = cls()
        object.__setattr__(instance, "_attributes", dict(row))
        object.__setattr__(instance, "_original", dict(row))
        object.__setattr__(instance, "_exists", True)
        return instance

    def fill(self, attributes: dict) -> "Model":
        for key, value in attributes.items():
            if not self.fillable or key in self.fillable or key == self.primary_key:
                self._attributes[key] = value
        return self

    def __getattr__(self, name: str):
        attrs = object.__getattribute__(self, "_attributes")
        if name in attrs:
            return attrs[name]
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

    def __setattr__(self, name: str, value) -> None:
        if name.startswith("_"):
            object.__setattr__(self, name, value)
        else:
            self._attributes[name] = value

    @classmethod
    def all(cls) -> list["Model"]:
        return cls.query().get()

    @classmethod
    def find(cls, record_id):
        return cls.query().find(record_id, primary_key=cls.primary_key)

    @classmethod
    def create(cls, attributes: dict) -> "Model":
        instance = cls(attributes)
        instance.save()
        return instance

    def save(self) -> bool:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        if self.timestamps:
            if not self._exists and "created_at" not in self._attributes:
                self._attributes["created_at"] = now
            self._attributes["updated_at"] = now

        if self._exists:
            pk_val = self._attributes.get(self.primary_key)
            dirty = {
                k: v
                for k, v in self._attributes.items()
                if k != self.primary_key and self._original.get(k) != v
            }
            if dirty:
                self.query().where(self.primary_key, pk_val).update(dirty)
        else:
            insert_data = {
                k: v for k, v in self._attributes.items() if k != self.primary_key
            }
            new_id = self.query().insert(insert_data)
            self._attributes[self.primary_key] = new_id
            object.__setattr__(self, "_exists", True)

        object.__setattr__(self, "_original", dict(self._attributes))
        return True

    def delete(self) -> bool:
        if not self._exists:
            return False
        pk_val = self._attributes.get(self.primary_key)
        self.query().where(self.primary_key, pk_val).delete()
        object.__setattr__(self, "_exists", False)
        return True

    def to_dict(self) -> dict:
        return {
            k: v for k, v in self._attributes.items() if k not in self.hidden
        }