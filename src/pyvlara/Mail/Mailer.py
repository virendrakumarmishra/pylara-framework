# pyvlara-framework/src/pyvlara/Mail/Mailer.py
import mimetypes
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from pyvlara.Mail.Mailable import Mailable


def build_email_message(
    to: list[str],
    mailable: Mailable,
    default_from: str = "noreply@pyvlara.local",
    app=None,
) -> EmailMessage:
    mailable.build()
    msg = EmailMessage()

    msg["Subject"] = mailable._subject or mailable.__class__.__name__
    msg["To"] = ", ".join(to)

    if isinstance(mailable._from, tuple):
        name, addr = mailable._from
        msg["From"] = f"{name} <{addr}>"
    else:
        msg["From"] = mailable._from or default_from

    if mailable._reply_to:
        msg["Reply-To"] = ", ".join(mailable._reply_to)
    if mailable._cc:
        msg["Cc"] = ", ".join(mailable._cc)
    if mailable._bcc:
        msg["Bcc"] = ", ".join(mailable._bcc)

    html_body, text_body = mailable.render(app=app)
    if text_body:
        msg.set_content(text_body)
        if html_body:
            msg.add_alternative(html_body, subtype="html")
    elif html_body:
        msg.set_content("This email requires an HTML-capable client.")
        msg.add_alternative(html_body, subtype="html")
    else:
        msg.set_content("")

    for file_path, as_name in mailable._attachments:
        path = Path(file_path)
        mime_type, _ = mimetypes.guess_type(path.name)
        maintype, subtype = (mime_type or "application/octet-stream").split("/", 1)
        msg.add_attachment(
            path.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=as_name or path.name,
        )

    return msg


class SmtpDriver:
    def __init__(self, config: dict[str, Any]):
        self.host = config.get("host", "127.0.0.1")
        self.port = int(config.get("port", 587))
        self.username = config.get("username")
        self.password = config.get("password")
        self.encryption = (config.get("encryption") or "tls").lower()

    def send(self, msg: EmailMessage) -> None:
        if self.encryption == "ssl":
            server = smtplib.SMTP_SSL(self.host, self.port)
        else:
            server = smtplib.SMTP(self.host, self.port)

        with server:
            if self.encryption == "tls":
                server.starttls()
            if self.username and self.password:
                server.login(self.username, self.password)
            server.send_message(msg)


class LogDriver:
    def send(self, msg: EmailMessage) -> None:
        print(f"\n   MAIL [LOG] To: {msg['To']} | Subject: {msg['Subject']}")
        print(f"   From: {msg['From']}")
        body = msg.get_body(preferencelist=("plain", "html"))
        if body:
            print(f"   Body:\n{body.get_content()}\n")


class ArrayDriver:
    def __init__(self):
        self.sent: list[EmailMessage] = []

    def send(self, msg: EmailMessage) -> None:
        self.sent.append(msg)


class PendingMail:
    def __init__(self, mailer: "Mailer", to: list[str]):
        self.mailer = mailer
        self.to = to

    def send(self, mailable: Mailable) -> None:
        if getattr(mailable, "should_queue", False):
            self.queue(mailable)
            return
        self.mailer.deliver(self.to, mailable)

    def queue(self, mailable: Mailable) -> None:
        from pyvlara.Mail.SendQueuedMailable import SendQueuedMailable
        from pyvlara.Support.Facades.Queue import Queue

        mailable_path = f"{mailable.__class__.__module__}.{mailable.__class__.__qualname__}"
        job = SendQueuedMailable(
            mailable_class=mailable_path,
            mailable_data=dict(mailable.__dict__),
            to=self.to,
            queue=getattr(mailable, "queue", "default"),
        )
        Queue.push(job, queue=job.queue)


class Mailer:
    def __init__(self, app=None, config: dict[str, Any] | None = None):
        self.app = app
        self.config = config or {}
        self.default_from = self.config.get("from", "noreply@pyvlara.local")
        driver_name = self.config.get("driver", "log").lower()

        if driver_name == "smtp":
            self.driver = SmtpDriver(self.config)
        elif driver_name == "array":
            self.driver = ArrayDriver()
        else:
            self.driver = LogDriver()

    def to(self, *recipients: str) -> PendingMail:
        return PendingMail(self, list(recipients))

    def deliver(self, to: list[str], mailable: Mailable) -> None:
        msg = build_email_message(to, mailable, default_from=self.default_from, app=self.app)
        self.driver.send(msg)