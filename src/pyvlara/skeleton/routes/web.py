from pyvlara.Session.Middleware import StartSession, VerifyCsrfToken
from pyvlara.Support.helpers import view
from app.Http.Controllers.UserController import UserController


def register(Route):
    Route.middleware(StartSession, VerifyCsrfToken).group(lambda r: (
        r.get("/", lambda: view("welcome")).name("home"),
    ))
    Route.middleware(StartSession, VerifyCsrfToken).group(lambda r: (
        r.resource("users", UserController),
    ))
