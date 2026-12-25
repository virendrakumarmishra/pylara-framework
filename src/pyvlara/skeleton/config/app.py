from pyvlara.Support.helpers import env

CONFIG = {
    "name": env("APP_NAME", "PyVLara"),
    "env": env("APP_ENV", "production"),
    "debug": env("APP_DEBUG", False),
    "url": env("APP_URL", "http://localhost"),
    "timezone": "UTC",
}