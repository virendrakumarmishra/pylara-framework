from pylara.Support.helpers import env

CONFIG = {
    "name": env("APP_NAME", "PyLara"),
    "env": env("APP_ENV", "production"),
    "debug": env("APP_DEBUG", False),
    "url": env("APP_URL", "http://localhost"),
    "timezone": "UTC",
}