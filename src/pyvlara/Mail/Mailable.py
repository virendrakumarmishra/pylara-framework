# pyvlara-framework/src/pyvlara/Mail/Mailable.py
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class Mailable(ABC):
    """Base class for Laravel-style Mailable emails."""

    should_queue: bool = False
    queue: str = "default"

    def __init__(self):
        self._subject: str = ""
        self._from: tuple[str, str] | str | None = None
        self._reply_to: list[str] = []
        self._cc: list[str] = []
        self._bcc: list[str] = []
        self._view_name: str | None = None
        self._view_data: dict[str, Any] = {}
        self._html: str | None = None
        self._text: str | None = None
        self._attachments: list[tuple[str, str | None]] = []  # (path, filename)

    @abstractmethod
    def build(self) -> "Mailable":
        """Configure the email subject, view/body, and attachments."""
        pass

    # -------------------------------------------------------------------------
    # Fluent Builders
    # -------------------------------------------------------------------------

    def subject(self, text: str) -> "Mailable":
        self._subject = text
        return self

    def from_address(self, email: str, name: str | None = None) -> "Mailable":
        self._from = (name, email) if name else email
        return self

    def reply_to(self, *emails: str) -> "Mailable":
        self._reply_to.extend(emails)
        return self

    def cc(self, *emails: str) -> "Mailable":
        self._cc.extend(emails)
        return self

    def bcc(self, *emails: str) -> "Mailable":
        self._bcc.extend(emails)
        return self

    def view(self, template: str, data: dict[str, Any] | None = None) -> "Mailable":
        self._view_name = template
        self._view_data = data or {}
        return self

    def html(self, content: str) -> "Mailable":
        self._html = content
        return self

    def text(self, content: str) -> "Mailable":
        self._text = content
        return self

    def attach(self, file_path: str | Path, as_name: str | None = None) -> "Mailable":
        self._attachments.append((str(file_path), as_name))
        return self

    def render(self, app=None) -> tuple[str | None, str | None]:
        """Return (html_body, text_body), rendering a view template if configured."""
        html_body = self._html
        text_body = self._text

        if self._view_name and app is not None:
            from pyvlara.View.ViewEngine import ViewEngine

            engine = app.make(ViewEngine)
            rendered = engine.render(self._view_name, self._view_data)
            html_body = rendered.content if hasattr(rendered, "content") else str(rendered)

        return html_body, text_body