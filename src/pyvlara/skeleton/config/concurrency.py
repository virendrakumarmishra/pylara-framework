from pyvlara.Support.helpers import env

CONFIG = {
    "default": env("CONCURRENCY_DRIVER", "thread"),
    "drivers": {
        "thread": {
            "max_workers": int(env("CONCURRENCY_MAX_WORKERS", 8)),
        },
        "process": {
            "max_workers": int(env("CONCURRENCY_PROCESS_WORKERS", 4)),
        },
        "sync": {},
    },
}
