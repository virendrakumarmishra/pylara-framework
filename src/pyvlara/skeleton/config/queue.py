from pyvlara.Support.helpers import env

CONFIG = {
    "default": env("QUEUE_CONNECTION", "sync"),
    "connections": {
        "sync": {
            "driver": "sync",
        },
        "database": {
            "driver": "database",
            "table": "jobs",
            "failed_table": "failed_jobs",
        },
    },
}