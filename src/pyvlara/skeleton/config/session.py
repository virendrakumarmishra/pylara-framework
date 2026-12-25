from pyvlara.Support.helpers import env

CONFIG = {
    "driver": str(env("SESSION_DRIVER", "file")).lower(),
    "lifetime": env("SESSION_LIFETIME", 120),
    "table": env("SESSION_TABLE", "sessions"),
}
