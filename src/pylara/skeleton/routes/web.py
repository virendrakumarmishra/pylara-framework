# my-test-app/routes/web.py
from pylara.Support.helpers import config
from app.Http.Controllers.UserController import UserController
from pylara.Support.helpers import view

def register(Route):
    # Route.get("/", lambda: "<h1>Welcome to PyLara!</h1>")
    Route.get("/hello/{name}", lambda name: f"<h1>Hello, {name}!</h1>")

    Route.get(
        "/config-test",
        lambda: {
            "app_name": config("app.name"),
            "debug_mode": config("app.debug"),
            "db_driver": config("database.default"),
            "sqlite_path": config("database.connections.sqlite.database"),
        },
    )
    Route.resource("users", UserController)
    # Protected route using the 'auth' middleware alias
    Route.get("/profile", lambda: {"message": "Secret Profile Data"}).middleware("auth")

    # Route.get("/test", (UserController, "test")).name("home")
    Route.get("/", (UserController, "index")).name("home")

    # Route.get(
    #     "/view",
    #     lambda: view(
    #         "welcome",
    #         {
    #             "developer": "PyLara Creator",
    #             "features": [
    #                 "Service Container & Auto-Wiring",
    #                 "Dot-Notation Config & .env",
    #                 "Resource Routing & Named Routes",
    #                 "Template Inheritance & Bytecode Caching",
    #             ],
    #         },
    #     ),
    # ).name("home")