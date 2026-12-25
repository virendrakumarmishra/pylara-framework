# pyvlara-framework/src/pyvlara/Database/Factory.py
from abc import ABC, abstractmethod
from typing import Any, Type


class Factory(ABC):
    """Base class for Eloquent-style model factories in PyVLara."""

    model: Type[Any] | None = None

    def __init__(self, count: int = 1, state: dict[str, Any] | None = None):
        self._count = count
        self._state = dict(state or {})

    @abstractmethod
    def definition(self) -> dict[str, Any]:
        """Define the model's default attributes."""
        pass

    @classmethod
    def new(cls) -> "Factory":
        return cls()

    def count(self, amount: int) -> "Factory":
        return self.__class__(count=max(1, int(amount)), state=self._state)

    def state(self, **attributes) -> "Factory":
        merged = dict(self._state)
        merged.update(attributes)
        return self.__class__(count=self._count, state=merged)

    def _build_attributes(self, overrides: dict[str, Any]) -> dict[str, Any]:
        attrs = dict(self.definition())
        attrs.update(self._state)
        attrs.update(overrides)
        return attrs

    def make(self, **overrides):
        """Instantiate model(s) without persisting them to the database."""
        if self.model is None:
            raise ValueError(f"Factory [{self.__class__.__name__}] must define a `model` class attribute.")

        if self._count == 1:
            return self.model(**self._build_attributes(overrides))

        return [
            self.model(**self._build_attributes(overrides))
            for _ in range(self._count)
        ]

    def create(self, **overrides):
        """Create and persist model(s) to the database."""
        if self.model is None:
            raise ValueError(f"Factory [{self.__class__.__name__}] must define a `model` class attribute.")

        if self._count == 1:
            return self._persist_one(self._build_attributes(overrides))

        return [
            self._persist_one(self._build_attributes(overrides))
            for _ in range(self._count)
        ]

    def _persist_one(self, attrs: dict[str, Any]):
        if hasattr(self.model, "create"):
            return self.model.create(attrs)
        instance = self.model(**attrs)
        instance.save()
        return instance