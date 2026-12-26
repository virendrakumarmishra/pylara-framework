from __future__ import annotations

import json
import math
import random
from collections import Counter
from typing import Any, Callable, Iterable


def _data_get(target: Any, key: str | None, default: Any = None) -> Any:
    """Resolve a dot-notation key against dicts, objects, or PyVLara Models."""
    if key is None:
        return target
    current = target
    for segment in str(key).split("."):
        if isinstance(current, dict) and segment in current:
            current = current[segment]
        elif hasattr(current, segment):
            current = getattr(current, segment)
        else:
            return default
    return current


def _to_plain(item: Any) -> Any:
    if hasattr(item, "to_dict") and callable(item.to_dict):
        return item.to_dict()
    if isinstance(item, Collection):
        return item.to_list()
    return item


class Collection:
    """Fluent Collection wrapping a list or dict."""

    def __init__(self, items: Iterable | dict | None = None):
        if items is None:
            self._items: list | dict = []
        elif isinstance(items, Collection):
            self._items = dict(items._items) if isinstance(items._items, dict) else list(items._items)
        elif isinstance(items, dict):
            self._items = dict(items)
        else:
            self._items = list(items)

    # ------------------------------------------------------------------
    # Creation & Conversion
    # ------------------------------------------------------------------

    @classmethod
    def make(cls, items: Iterable | dict | None = None) -> Collection:
        return cls(items)

    @classmethod
    def wrap(cls, value: Any) -> Collection:
        if isinstance(value, Collection):
            return value
        if value is None:
            return cls([])
        if isinstance(value, (list, tuple, set, dict)):
            return cls(value)
        return cls([value])

    @classmethod
    def times(cls, number: int, callback: Callable[[int], Any] | None = None) -> Collection:
        if number < 1:
            return cls([])
        if callback is None:
            return cls(range(1, number + 1))
        return cls(callback(i) for i in range(1, number + 1))

    def all(self) -> list | dict:
        return dict(self._items) if isinstance(self._items, dict) else list(self._items)

    def to_list(self) -> list:
        if isinstance(self._items, dict):
            return [_to_plain(v) for v in self._items.values()]
        return [_to_plain(v) for v in self._items]

    def to_dict(self) -> dict:
        if isinstance(self._items, dict):
            return {k: _to_plain(v) for k, v in self._items.items()}
        return {i: _to_plain(v) for i, v in enumerate(self._items)}

    def to_json(self, **kwargs) -> str:
        raw = self.to_dict() if isinstance(self._items, dict) else self.to_list()
        return json.dumps(raw, **kwargs)

    def count(self) -> int:
        return len(self._items)

    def is_empty(self) -> bool:
        return len(self._items) == 0

    def is_not_empty(self) -> bool:
        return not self.is_empty()

    # ------------------------------------------------------------------
    # Filtering & Searching
    # ------------------------------------------------------------------

    def filter(self, callback: Callable | None = None) -> Collection:
        if isinstance(self._items, dict):
            if callback is None:
                return Collection({k: v for k, v in self._items.items() if v})
            return Collection({k: v for k, v in self._items.items() if callback(v, k)})
        if callback is None:
            return Collection([v for v in self._items if v])
        return Collection([v for v in self._items if callback(v)])

    def reject(self, callback: Callable | Any) -> Collection:
        if callable(callback):
            return self.filter(lambda v, *args: not callback(v, *args))
        return self.filter(lambda v, *args: v != callback)

    def where(self, key: str, operator_or_value: Any, value: Any = None) -> Collection:
        if value is None:
            op, target = "=", operator_or_value
        else:
            op, target = operator_or_value, value

        def match(item) -> bool:
            actual = _data_get(item, key)
            if op in ("=", "=="):
                return actual == target
            if op in ("!=", "<>"):
                return actual != target
            if op == ">":
                return actual is not None and actual > target
            if op == ">=":
                return actual is not None and actual >= target
            if op == "<":
                return actual is not None and actual < target
            if op == "<=":
                return actual is not None and actual <= target
            if op == "in":
                return actual in target
            raise ValueError(f"Unsupported operator [{op}].")

        return Collection([v for v in self._values_list() if match(v)])

    def where_in(self, key: str, values: Iterable) -> Collection:
        allowed = set(values)
        return Collection([v for v in self._values_list() if _data_get(v, key) in allowed])

    def where_not_in(self, key: str, values: Iterable) -> Collection:
        blocked = set(values)
        return Collection([v for v in self._values_list() if _data_get(v, key) not in blocked])

    def where_null(self, key: str | None = None) -> Collection:
        return Collection([v for v in self._values_list() if _data_get(v, key) is None])

    def where_not_null(self, key: str | None = None) -> Collection:
        return Collection([v for v in self._values_list() if _data_get(v, key) is not None])

    def where_between(self, key: str, bounds: tuple | list) -> Collection:
        low, high = bounds[0], bounds[1]
        return Collection([
            v for v in self._values_list()
            if (val := _data_get(v, key)) is not None and low <= val <= high
        ])

    def first(self, callback: Callable | None = None, default: Any = None) -> Any:
        for item in self._values_list():
            if callback is None or callback(item):
                return item
        return default

    def last(self, callback: Callable | None = None, default: Any = None) -> Any:
        for item in reversed(self._values_list()):
            if callback is None or callback(item):
                return item
        return default

    def first_where(self, key: str, operator_or_value: Any, value: Any = None) -> Any:
        return self.where(key, operator_or_value, value).first()

    def contains(self, key_or_value: Any, value: Any = None) -> bool:
        if callable(key_or_value):
            return any(key_or_value(v) for v in self._values_list())
        if value is not None:
            return any(_data_get(v, key_or_value) == value for v in self._values_list())
        return key_or_value in self._values_list()

    def every(self, callback: Callable) -> bool:
        return all(callback(v) for v in self._values_list())

    def some(self, callback: Callable) -> bool:
        return any(callback(v) for v in self._values_list())

    def after(self, value: Any, strict: bool = False) -> Any:
        """Return the item after the given value or callback match, or None if not found or last."""
        items = self._values_list()
        for idx, item in enumerate(items):
            matched = value(item, idx) if callable(value) else (
                (item == value and type(item) is type(value)) if strict else item == value
            )
            if matched:
                return items[idx + 1] if idx + 1 < len(items) else None
        return None

    def before(self, value: Any, strict: bool = False) -> Any:
        """Return the item before the given value or callback match, or None if not found or first."""
        items = self._values_list()
        for idx, item in enumerate(items):
            matched = value(item, idx) if callable(value) else (
                (item == value and type(item) is type(value)) if strict else item == value
            )
            if matched:
                return items[idx - 1] if idx > 0 else None
        return None

    # ------------------------------------------------------------------
    # Transforming & Mapping
    # ------------------------------------------------------------------

    def map(self, callback: Callable) -> Collection:
        if isinstance(self._items, dict):
            return Collection({k: callback(v, k) for k, v in self._items.items()})
        return Collection([callback(v) for v in self._items])

    def flat_map(self, callback: Callable) -> Collection:
        result: list = []
        for v in self._values_list():
            mapped = callback(v)
            if isinstance(mapped, Collection):
                result.extend(mapped._values_list())
            elif isinstance(mapped, (list, tuple)):
                result.extend(mapped)
            else:
                result.append(mapped)
        return Collection(result)

    def pluck(self, value_key: str, key_by: str | None = None) -> Collection:
        if key_by is not None:
            return Collection({
                _data_get(item, key_by): _data_get(item, value_key)
                for item in self._values_list()
            })
        return Collection([_data_get(item, value_key) for item in self._values_list()])

    def group_by(self, group_key: str | Callable) -> Collection:
        grouped: dict = {}
        for item in self._values_list():
            k = group_key(item) if callable(group_key) else _data_get(item, group_key)
            grouped.setdefault(k, []).append(item)
        return Collection({k: Collection(v) for k, v in grouped.items()})

    def key_by(self, key: str | Callable) -> Collection:
        return Collection({
            (key(item) if callable(key) else _data_get(item, key)): item
            for item in self._values_list()
        })

    def unique(self, key: str | Callable | None = None) -> Collection:
        seen = set()
        out = []
        for item in self._values_list():
            marker = key(item) if callable(key) else _data_get(item, key)
            if marker not in seen:
                seen.add(marker)
                out.append(item)
        return Collection(out)

    def chunk(self, size: int) -> Collection:
        items = self._values_list()
        return Collection([Collection(items[i:i + size]) for i in range(0, len(items), size)])

    def flatten(self, depth: int | None = None) -> Collection:
        def _flat(seq, d):
            out = []
            for item in seq:
                if isinstance(item, Collection):
                    item = item.all()
                if isinstance(item, (list, tuple)) and (d is None or d > 0):
                    out.extend(_flat(item, None if d is None else d - 1))
                elif isinstance(item, dict) and (d is None or d > 0):
                    out.extend(_flat(item.values(), None if d is None else d - 1))
                else:
                    out.append(item)
            return out

        return Collection(_flat(self._values_list(), depth))

    def keys(self) -> Collection:
        if isinstance(self._items, dict):
            return Collection(list(self._items.keys()))
        return Collection(list(range(len(self._items))))

    def values(self) -> Collection:
        return Collection(self._values_list())

    def only(self, *keys: str) -> Collection:
        if isinstance(self._items, dict):
            return Collection({k: self._items[k] for k in keys if k in self._items})
        return Collection([])

    def except_(self, *keys: str) -> Collection:
        if isinstance(self._items, dict):
            excluded = set(keys)
            return Collection({k: v for k, v in self._items.items() if k not in excluded})
        return self.values()

    def take(self, limit: int) -> Collection:
        items = self._values_list()
        return Collection(items[:limit] if limit >= 0 else items[limit:])

    def skip(self, count: int) -> Collection:
        return Collection(self._values_list()[count:])

    def for_page(self, page: int, per_page: int) -> Collection:
        offset = max(0, (page - 1) * per_page)
        return Collection(self._values_list()[offset:offset + per_page])

    def merge(self, other: Iterable | dict) -> Collection:
        other_items = other.all() if isinstance(other, Collection) else other
        if isinstance(self._items, dict) and isinstance(other_items, dict):
            return Collection({**self._items, **other_items})
        return Collection(self._values_list() + list(other_items.values() if isinstance(other_items, dict) else other_items))

    def pipe(self, callback: Callable) -> Any:
        return callback(self)

    def tap(self, callback: Callable) -> Collection:
        callback(self)
        return self

    def each(self, callback: Callable) -> Collection:
        for item in self._values_list():
            if callback(item) is False:
                break
        return self

    # ------------------------------------------------------------------
    # Sorting & Ordering
    # ------------------------------------------------------------------

    def sort(self, reverse: bool = False) -> Collection:
        return Collection(sorted(self._values_list(), reverse=reverse))

    def sort_desc(self) -> Collection:
        return self.sort(reverse=True)

    def sort_by(self, key: str | Callable, reverse: bool = False) -> Collection:
        key_fn = key if callable(key) else lambda item: _data_get(item, key)
        return Collection(sorted(self._values_list(), key=key_fn, reverse=reverse))

    def sort_by_desc(self, key: str | Callable) -> Collection:
        return self.sort_by(key, reverse=True)

    def reverse(self) -> Collection:
        return Collection(list(reversed(self._values_list())))

    def shuffle(self) -> Collection:
        items = self._values_list()
        random.shuffle(items)
        return Collection(items)

    # ------------------------------------------------------------------
    # Aggregates
    # ------------------------------------------------------------------

    def sum(self, key: str | Callable | None = None) -> int | float:
        vals = self._numeric_values(key)
        return sum(vals)

    def avg(self, key: str | Callable | None = None) -> float | None:
        vals = self._numeric_values(key)
        return (sum(vals) / len(vals)) if vals else None

    average = avg

    def min(self, key: str | Callable | None = None) -> Any:
        vals = self._numeric_values(key)
        return min(vals) if vals else None

    def max(self, key: str | Callable | None = None) -> Any:
        vals = self._numeric_values(key)
        return max(vals) if vals else None

    def median(self, key: str | Callable | None = None) -> float | None:
        vals = sorted(self._numeric_values(key))
        n = len(vals)
        if n == 0:
            return None
        mid = n // 2
        return vals[mid] if n % 2 == 1 else (vals[mid - 1] + vals[mid]) / 2

    def mode(self, key: str | Callable | None = None) -> list | None:
        vals = self._numeric_values(key)
        if not vals:
            return None
        counts = Counter(vals)
        top = max(counts.values())
        return [k for k, v in counts.items() if v == top]

    def reduce(self, callback: Callable, initial: Any = None) -> Any:
        carry = initial
        for item in self._values_list():
            carry = callback(carry, item)
        return carry

    def implode(self, separator: str = ",", key: str | None = None) -> str:
        items = self.pluck(key)._values_list() if key else self._values_list()
        return separator.join(str(x) for x in items)

    join = implode

    # ------------------------------------------------------------------
    # Mutators (in-place)
    # ------------------------------------------------------------------

    def push(self, *values: Any) -> Collection:
        if not isinstance(self._items, list):
            self._items = list(self._items.values())
        self._items.extend(values)
        return self

    def prepend(self, value: Any) -> Collection:
        if not isinstance(self._items, list):
            self._items = list(self._items.values())
        self._items.insert(0, value)
        return self

    def pop(self) -> Any:
        return self._items.pop() if self._items else None

    def put(self, key: Any, value: Any) -> Collection:
        if not isinstance(self._items, dict):
            self._items = {i: v for i, v in enumerate(self._items)}
        self._items[key] = value
        return self

    def pull(self, key: Any, default: Any = None) -> Any:
        if isinstance(self._items, dict):
            return self._items.pop(key, default)
        if isinstance(key, int) and 0 <= key < len(self._items):
            return self._items.pop(key)
        return default

    def forget(self, *keys: Any) -> Collection:
        if isinstance(self._items, dict):
            for k in keys:
                self._items.pop(k, None)
        return self

    def transform(self, callback: Callable) -> Collection:
        if isinstance(self._items, dict):
            self._items = {k: callback(v, k) for k, v in self._items.items()}
        else:
            self._items = [callback(v) for v in self._items]
        return self

    # ------------------------------------------------------------------
    # Helpers & Python Protocols
    # ------------------------------------------------------------------

    def _values_list(self) -> list:
        return list(self._items.values()) if isinstance(self._items, dict) else list(self._items)

    def _numeric_values(self, key: str | Callable | None) -> list:
        raw = self._values_list()
        if key is None:
            return [v for v in raw if v is not None]
        fn = key if callable(key) else lambda item: _data_get(item, key)
        return [val for item in raw if (val := fn(item)) is not None]

    def __iter__(self):
        return iter(self._items)

    def __len__(self) -> int:
        return len(self._items)

    def __getitem__(self, index):
        return self._items[index]

    def __contains__(self, item) -> bool:
        return item in self._items

    def __bool__(self) -> bool:
        return bool(self._items)

    def __repr__(self) -> str:
        return f"Collection({self._items!r})"
