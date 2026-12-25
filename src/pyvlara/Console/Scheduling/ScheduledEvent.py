# pyvlara-framework/src/pyvlara/Console/Scheduling/ScheduledEvent.py
from datetime import datetime
from typing import Callable


class ScheduledEvent:
    """Represents a single scheduled task with a cron expression."""

    def __init__(self, action: Callable, description: str = ""):
        self.action = action
        self.description = description
        self.expression = "* * * * *"  # Default: every minute

    # -------------------------------------------------------------------------
    # Fluent Frequency Helpers
    # -------------------------------------------------------------------------

    def cron(self, expression: str) -> "ScheduledEvent":
        self.expression = expression.strip()
        return self

    def every_minute(self) -> "ScheduledEvent":
        return self.cron("* * * * *")

    def every_five_minutes(self) -> "ScheduledEvent":
        return self.cron("*/5 * * * *")

    def every_ten_minutes(self) -> "ScheduledEvent":
        return self.cron("*/10 * * * *")

    def every_fifteen_minutes(self) -> "ScheduledEvent":
        return self.cron("*/15 * * * *")

    def every_thirty_minutes(self) -> "ScheduledEvent":
        return self.cron("*/30 * * * *")

    def hourly(self) -> "ScheduledEvent":
        return self.cron("0 * * * *")

    def hourly_at(self, minute: int) -> "ScheduledEvent":
        return self.cron(f"{int(minute)} * * * *")

    def daily(self) -> "ScheduledEvent":
        return self.cron("0 0 * * *")

    def daily_at(self, time_str: str) -> "ScheduledEvent":
        hour, minute = time_str.split(":", 1)
        return self.cron(f"{int(minute)} {int(hour)} * * *")

    def weekly(self) -> "ScheduledEvent":
        return self.cron("0 0 * * 0")  # Sunday at 00:00

    def monthly(self) -> "ScheduledEvent":
        return self.cron("0 0 1 * *")

    # -------------------------------------------------------------------------
    # Cron Matching & Execution
    # -------------------------------------------------------------------------

    def is_due(self, now: datetime | None = None) -> bool:
        """Return True if this event's cron expression matches `now`."""
        now = now or datetime.now()
        parts = self.expression.split()
        if len(parts) != 5:
            raise ValueError(f"Invalid cron expression: '{self.expression}'")

        minute, hour, day, month, weekday = parts
        # Cron weekday: 0 = Sunday, 1 = Monday, ..., 6 = Saturday
        cron_weekday = (now.weekday() + 1) % 7

        return (
            self._matches_field(minute, now.minute, 0, 59)
            and self._matches_field(hour, now.hour, 0, 23)
            and self._matches_field(day, now.day, 1, 31)
            and self._matches_field(month, now.month, 1, 12)
            and self._matches_field(weekday, cron_weekday, 0, 6)
        )

    @staticmethod
    def _matches_field(field: str, value: int, min_val: int, max_val: int) -> bool:
        for segment in field.split(","):
            segment = segment.strip()
            if segment == "*":
                return True
            if segment.startswith("*/"):
                step = int(segment[2:])
                if step > 0 and (value - min_val) % step == 0:
                    return True
            elif "-" in segment:
                start_s, end_s = segment.split("-", 1)
                if int(start_s) <= value <= int(end_s):
                    return True
            else:
                if int(segment) == value:
                    return True
        return False

    def run(self) -> None:
        self.action()