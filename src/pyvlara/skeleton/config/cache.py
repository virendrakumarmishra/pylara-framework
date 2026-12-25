from pyvlara.Support.helpers import base_path, env

CONFIG = {
    "default": env("CACHE_STORE", "file"),
    "stores": {
        "array": {
            "driver": "array",
        },
        "file": {
            "driver": "file",
            "path": str(base_path("storage/framework/cache/data")),
        },
        "database": {
            "driver": "database",
            "table": "cache_entries",
        },
    },
}
