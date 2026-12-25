# pyvlara-framework/src/pyvlara/Database/Model.py
from datetime import datetime, timezone
import re
from typing import Any
from pyvlara.Database.QueryBuilder import QueryBuilder


def _to_snake_case(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


class Model:
    table: str = ""
    primary_key: str = "id"
    fillable: list[str] = []
    hidden: list[str] = []
    timestamps: bool = True
    _observers: dict[type, list[Any]] = {}

    def __init__(self, attributes: dict | None = None, exists: bool = False):
        object.__setattr__(self, "_attributes", {})
        object.__setattr__(self, "_relations", {})
        object.__setattr__(self, "exists", exists)
        if attributes:
            self.fill(attributes)

    @classmethod
    def get_table(cls) -> str:
        if cls.table:
            return cls.table
        snake = _to_snake_case(cls.__name__)
        return snake if snake.endswith("s") else f"{snake}s"

    @classmethod
    def query(cls) -> QueryBuilder:
        from pyvlara.Database.Connection import Connection
        from pyvlara.Support.helpers import app

        return QueryBuilder(app(Connection), cls.get_table(), model_cls=cls)

    @classmethod
    def all(cls) -> list["Model"]:
        return cls.query().get()

    @classmethod
    def paginate(cls, per_page: int = 15, page: int | None = None):
        return cls.query().paginate(per_page=per_page, page=page)

    @classmethod
    def find(cls, record_id):
        if record_id is None:
            return None
        return cls.query().where(cls.primary_key, record_id).first()

    @classmethod
    def where(cls, column: str, operator_or_value, value=None) -> QueryBuilder:
        return cls.query().where(column, operator_or_value, value)

    @classmethod
    def order_by(cls, column: str, direction: str = "ASC") -> QueryBuilder:
        return cls.query().order_by(column, direction)

    @classmethod
    def with_(cls, *relations: str) -> QueryBuilder:
        return cls.query().with_(*relations)

    @classmethod
    def create(cls, attributes: dict) -> "Model":
        instance = cls()
        instance.fill(attributes)
        instance.save()
        return instance

    def fill(self, attributes: dict) -> "Model":
        for key, value in attributes.items():
            if (
                not self.fillable
                or key in self.fillable
                or key == self.primary_key
                or key in ("created_at", "updated_at")
            ):
                self._attributes[key] = value
        return self

    def save(self) -> bool:
        if not self._fire_model_event("saving", halt=True):
            return False

        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        is_update = bool(self.exists and self.primary_key in self._attributes)

        if is_update:
            if not self._fire_model_event("updating", halt=True):
                return False
            if self.timestamps:
                self._attributes["updated_at"] = now
            pk_val = self._attributes[self.primary_key]
            payload = {k: v for k, v in self._attributes.items() if k != self.primary_key}
            self.query().where(self.primary_key, pk_val).update(payload)
            self._fire_model_event("updated", halt=False)
        else:
            if not self._fire_model_event("creating", halt=True):
                return False
            if self.timestamps:
                self._attributes["updated_at"] = now
                if "created_at" not in self._attributes:
                    self._attributes["created_at"] = now
            inserted_id = self.query().insert(self._attributes)
            self._attributes[self.primary_key] = inserted_id
            self.exists = True
            self._fire_model_event("created", halt=False)

        self._fire_model_event("saved", halt=False)
        return True

    def delete(self) -> bool:
        if not self.exists or self.primary_key not in self._attributes:
            return False

        if not self._fire_model_event("deleting", halt=True):
            return False

        pk_val = self._attributes[self.primary_key]
        self.query().where(self.primary_key, pk_val).delete()
        self.exists = False
        self._fire_model_event("deleted", halt=False)
        return True

    # -------------------------------------------------------------------------
    # Eloquent Relationships
    # -------------------------------------------------------------------------

    def has_many(
        self,
        related_cls: type["Model"],
        foreign_key: str | None = None,
        local_key: str | None = None,
    ) -> QueryBuilder:
        fk = foreign_key or f"{_to_snake_case(self.__class__.__name__)}_id"
        lk = local_key or self.primary_key
        local_val = self._attributes.get(lk)
        return related_cls.where(fk, local_val)

    def has_one(
        self,
        related_cls: type["Model"],
        foreign_key: str | None = None,
        local_key: str | None = None,
    ):
        fk = foreign_key or f"{_to_snake_case(self.__class__.__name__)}_id"
        lk = local_key or self.primary_key
        local_val = self._attributes.get(lk)
        return related_cls.where(fk, local_val).first()

    def belongs_to(
        self,
        related_cls: type["Model"],
        foreign_key: str | None = None,
        owner_key: str | None = None,
    ):
        fk = foreign_key or f"{_to_snake_case(related_cls.__name__)}_id"
        ok = owner_key or related_cls.primary_key
        fk_val = self._attributes.get(fk)
        if fk_val is None:
            return None
        return related_cls.where(ok, fk_val).first()

    def belongs_to_many(
        self,
        related_cls: type["Model"],
        table: str | None = None,
        foreign_pivot_key: str | None = None,
        related_pivot_key: str | None = None,
        parent_key: str | None = None,
        related_key: str | None = None,
    ):
        import inspect
        from pyvlara.Database.Relations.BelongsToMany import BelongsToMany

        parent_snake = _to_snake_case(self.__class__.__name__)
        related_snake = _to_snake_case(related_cls.__name__)

        # Laravel convention: alphabetical singular table names joined by "_" (e.g., post_tag)
        pivot_table = table or "_".join(sorted([parent_snake, related_snake]))
        fk_pivot = foreign_pivot_key or f"{parent_snake}_id"
        rk_pivot = related_pivot_key or f"{related_snake}_id"
        p_key = parent_key or self.primary_key
        r_key = related_key or related_cls.primary_key

        # Detect the calling relationship method name (e.g., "tags") so attach/sync clears cache
        caller_frame = inspect.currentframe().f_back
        rel_name = caller_frame.f_code.co_name if caller_frame else None

        return BelongsToMany(
            parent=self,
            related_cls=related_cls,
            table=pivot_table,
            foreign_pivot_key=fk_pivot,
            related_pivot_key=rk_pivot,
            parent_key=p_key,
            related_key=r_key,
            relation_name=rel_name,
        )

    def load(self, *relations: str) -> "Model":
        """Eagerly load one or more relationship names onto this model instance."""
        from pyvlara.Database.Relations.BelongsToMany import BelongsToMany

        for rel_name in relations:
            if rel_name in self._relations:
                continue
            attr = getattr(type(self), rel_name, None)
            if callable(attr):
                result = attr(self)
                if isinstance(result, (QueryBuilder, BelongsToMany)):
                    self._relations[rel_name] = result.get()
                else:
                    self._relations[rel_name] = result
        return self

    # -------------------------------------------------------------------------
    # Attribute Access & Serialization
    # -------------------------------------------------------------------------

    _INTERNAL_ATTRS = frozenset({
        "_attributes", "_relations", "exists", "table", "primary_key",
        "fillable", "hidden", "timestamps", "_INTERNAL_ATTRS", "_observers",
        "get_table", "query", "all", "find", "where", "order_by",
        "with_", "create", "hydrate", "fill", "save", "delete",
        "has_many", "has_one", "belongs_to", "belongs_to_many", "load",
        "to_dict", "paginate", "observe", "flush_observers", "_fire_model_event",
    })

    def __getattribute__(self, name: str):
        if name.startswith("__") or name in Model._INTERNAL_ATTRS:
            return object.__getattribute__(self, name)

        attrs = object.__getattribute__(self, "_attributes")
        if name in attrs:
            return attrs[name]

        relations = object.__getattribute__(self, "_relations")
        if name in relations:
            return relations[name]

        # Check if `name` is a relationship method defined on the subclass (e.g. User.posts, Post.tags)
        cls_attr = getattr(type(self), name, None)
        if callable(cls_attr):
            from pyvlara.Database.Relations.BelongsToMany import BelongsToMany

            result = cls_attr(self)
            resolved = (
                result.get()
                if isinstance(result, (QueryBuilder, BelongsToMany))
                else result
            )
            relations[name] = resolved
            return resolved

        return object.__getattribute__(self, name)

    def __setattr__(self, name: str, value) -> None:
        if name in ("_attributes", "_relations", "exists"):
            object.__setattr__(self, name, value)
        else:
            self._attributes[name] = value

    def to_dict(self) -> dict:
        data = {k: v for k, v in self._attributes.items() if k not in self.hidden}
        for rel_name, rel_val in self._relations.items():
            if isinstance(rel_val, list):
                data[rel_name] = [
                    item.to_dict() if isinstance(item, Model) else item
                    for item in rel_val
                ]
            elif isinstance(rel_val, Model):
                data[rel_name] = rel_val.to_dict()
            else:
                data[rel_name] = rel_val
        return data

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self._attributes}>"

    @classmethod
    def hydrate(cls, row: dict) -> "Model":
        return cls(dict(row), exists=True)

    # -------------------------------------------------------------------------
    # Observers & Model Lifecycle Events
    # -------------------------------------------------------------------------

    @classmethod
    def observe(cls, observer_cls: Any) -> None:
        """Register an observer class or instance for this model."""
        cls._observers.setdefault(cls, []).append(observer_cls)

    @classmethod
    def flush_observers(cls) -> None:
        """Remove all registered observers for this model."""
        cls._observers.pop(cls, None)

    def _fire_model_event(self, event_name: str, halt: bool = True) -> bool:
        """
        Fire a lifecycle event on registered observers and the Event Dispatcher.
        Returns False if an observer or listener halts the operation by returning False.
        """
        observers = self.__class__._observers.get(self.__class__, [])
        for observer in observers:
            instance = observer() if isinstance(observer, type) else observer
            hook = getattr(instance, event_name, None)
            if callable(hook):
                result = hook(self)
                if halt and result is False:
                    return False

        # Also broadcast through the Event Dispatcher (e.g. "model.created: Post")
        try:
            from pyvlara.Events.Dispatcher import Dispatcher
            from pyvlara.Support.helpers import app

            dispatcher = app(Dispatcher)
            full_event = f"model.{event_name}: {self.__class__.__name__}"
            if dispatcher.has_listeners(full_event):
                responses = dispatcher.dispatch(full_event, payload=self)
                if halt and responses and False in responses:
                    return False
        except Exception:
            pass

        return True