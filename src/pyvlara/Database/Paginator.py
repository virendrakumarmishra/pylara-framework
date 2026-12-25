import math
from pyvlara.Database.Model import Model


class Paginator:
    def __init__(self, items: list, total: int, per_page: int, current_page: int):
        self.items = items
        self.total = int(total)
        self.per_page = max(1, int(per_page))
        self.current_page = max(1, int(current_page))
        self.last_page = max(1, math.ceil(self.total / self.per_page))

    @property
    def has_more_pages(self) -> bool:
        return self.current_page < self.last_page

    @property
    def prev_page(self) -> int | None:
        return self.current_page - 1 if self.current_page > 1 else None

    @property
    def next_page(self) -> int | None:
        return self.current_page + 1 if self.has_more_pages else None

    def to_dict(self) -> dict:
        serialized_items = [
            item.to_dict() if isinstance(item, Model) else item
            for item in self.items
        ]
        return {
            "data": serialized_items,
            "current_page": self.current_page,
            "last_page": self.last_page,
            "per_page": self.per_page,
            "total": self.total,
            "prev_page": self.prev_page,
            "next_page": self.next_page,
        }

    def __iter__(self):
        return iter(self.items)

    def __len__(self):
        return len(self.items)