CONFIG = {
    "defaults": {
        "guard": "web",
    },
    "guards": {
        "web": {
            "driver": "session",
            "provider": "users",
        },
        "api": {
            "driver": "token",
            "provider": "users",
        },
    },
    "providers": {
        "users": {
            "model": "app.Models.User.User",
        },
    },
}
