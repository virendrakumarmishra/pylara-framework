from pathlib import Path
from pyvlara.Foundation.Application import Application
from app.Http.Middleware.Authenticate import Authenticate
from app.Providers.AppServiceProvider import AppServiceProvider

BASE_PATH = Path(__file__).resolve().parent.parent

app = (
    Application.configure(base_path=BASE_PATH)
    .with_routing(
        web=BASE_PATH / "routes/web.py",
        api=BASE_PATH / "routes/api.py",
        commands=BASE_PATH / "routes/console.py",
        health="/up",
    )
    .with_middleware(
        lambda middleware: middleware.alias({
            "auth": Authenticate,
        })
    )
    .create()
)

AppServiceProvider(app).boot()
