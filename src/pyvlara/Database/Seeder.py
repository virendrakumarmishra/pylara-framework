# pyvlara-framework/src/pyvlara/Database/Seeder.py
import inspect
from abc import ABC, abstractmethod
from typing import Iterable, Type


class Seeder(ABC):
    """Base class for database seeders in PyVLara."""

    def __init__(self, app=None):
        self.app = app

    @abstractmethod
    def run(self) -> None:
        """Execute the database seeds."""
        pass

    def call(self, seeders: Type["Seeder"] | Iterable[Type["Seeder"]]) -> None:
        """Run one or more child seeder classes."""
        items = seeders if isinstance(seeders, (list, tuple)) else [seeders]
        for seeder_cls in items:
            if not inspect.isclass(seeder_cls) or not issubclass(seeder_cls, Seeder):
                raise TypeError(f"Expected a Seeder subclass, got {seeder_cls!r}.")
            instance = seeder_cls(self.app)
            print(f"   INFO  Seeding: {seeder_cls.__name__}")
            instance.run()