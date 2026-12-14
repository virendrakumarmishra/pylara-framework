# my-test-app/routes/web.py
from pylara.Support.helpers import view

def register(Route):
    Route.get("/", lambda: view("welcome")).name("home")