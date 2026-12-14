from pylara.Support.helpers import env, base_path

CONFIG = {
    "default": env("DB_CONNECTION", "sqlite"),
    "connections": {
        "sqlite": {
            "driver": "sqlite",
            "database": env("DB_DATABASE", str(base_path("database/database.sqlite"))),
        },
        "mysql": {
            "driver": "mysql",
            "host": env("DB_HOST", "127.0.0.1"),
            "port": env("DB_PORT", 3306),
            "database": env("DB_DATABASE", "pylara"),
            "username": env("DB_USERNAME", "root"),
            "password": env("DB_PASSWORD", ""),
        },
    },
}