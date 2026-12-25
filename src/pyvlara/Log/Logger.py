# pyvlara-framework/src/pyvlara/Log/Logger.py
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class Logger:
    def __init__(self, log_file: Path, env_name: str = "local"):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.env_name = env_name

        self._logger = logging.getLogger(f"pyvlara.{id(self)}")
        self._logger.setLevel(logging.DEBUG)
        self._logger.propagate = False

        if not self._logger.handlers:
            handler = RotatingFileHandler(
                str(self.log_file),
                maxBytes=5 * 1024 * 1024,  # 5 MB per log file
                backupCount=5,
                encoding="utf-8",
            )
            formatter = logging.Formatter(
                fmt=f"[%(asctime)s] {self.env_name}.%(levelname)s: %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            handler.setFormatter(formatter)
            self._logger.addHandler(handler)

    def debug(self, message: str) -> None:
        self._logger.debug(message)

    def info(self, message: str) -> None:
        self._logger.info(message)

    def warning(self, message: str) -> None:
        self._logger.warning(message)

    def error(self, message: str) -> None:
        self._logger.error(message)


class Log:
    """Static facade-style helper for Laravel-like Log.info() / Log.error() calls."""

    @staticmethod
    def _instance() -> Logger:
        from pyvlara.Support.helpers import app

        return app(Logger)

    @classmethod
    def debug(cls, message: str) -> None:
        cls._instance().debug(message)

    @classmethod
    def info(cls, message: str) -> None:
        cls._instance().info(message)

    @classmethod
    def warning(cls, message: str) -> None:
        cls._instance().warning(message)

    @classmethod
    def error(cls, message: str) -> None:
        cls._instance().error(message)