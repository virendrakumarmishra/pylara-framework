# config/mail.py
from pyvlara.Support.helpers import env


CONFIG = {
    "driver": env("MAIL_MAILER", "log"),
    "host": env("MAIL_HOST", "127.0.0.1"),
    "port": int(env("MAIL_PORT", 587)),
    "username": env("MAIL_USERNAME") or None,
    "password": env("MAIL_PASSWORD") or None,
    "encryption": env("MAIL_ENCRYPTION", "tls"),
    "from": env("MAIL_FROM_ADDRESS", "noreply@pyvlara.local"),
    "from_name": env("MAIL_FROM_NAME", "PyVLara"),
}
