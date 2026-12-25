from pyvlara.Support.helpers import env, base_path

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
            "database": env("DB_DATABASE", "pyvlara"),
            "username": env("DB_USERNAME", "root"),
            "password": env("DB_PASSWORD", ""),
            "charset": env("DB_CHARSET", "utf8mb4"),
        },
        "pgsql": {
            "driver": "pgsql",
            "host": env("DB_HOST", "127.0.0.1"),
            "port": env("DB_PORT", 5432),
            "database": env("DB_DATABASE", "pyvlara"),
            "username": env("DB_USERNAME", "postgres"),
            "password": env("DB_PASSWORD", ""),
            "schema": env("DB_SCHEMA", "public"),
        },
    },
}
