# pyvlara-framework/src/pyvlara/Exceptions/ExceptionHandler.py
import html
import traceback
from pyvlara.Http.Request import Request
from pyvlara.Http.Response import Response
from pyvlara.Log.Logger import Logger


class ExceptionHandler:
    dont_report: list[type[Exception]] = []

    def __init__(self, app: "Application"):
        self.app = app

    def report(self, exc: Exception) -> None:
        if any(isinstance(exc, ignored) for ignored in self.dont_report):
            return
        logger: Logger = self.app.make(Logger)
        tb = traceback.format_exc()
        logger.error(f"{type(exc).__name__}: {exc}\n{tb}")

    def render(self, request: Request, exc: Exception) -> Response:
        from pyvlara.Support.helpers import config

        debug = bool(config("app.debug", False))
        wants_json = (
            request.path.startswith("/api")
            or "application/json" in request.header("Accept", "")
        )

        if wants_json:
            payload = {"message": str(exc) if debug else "Server Error"}
            if debug:
                payload["exception"] = type(exc).__name__
                payload["trace"] = traceback.format_exc().splitlines()
            return Response(payload, status=500)

        if not debug:
            return Response(
                "<h1>500 | Server Error</h1><p>Something went wrong.</p>",
                status=500,
                headers={"Content-Type": "text/html; charset=utf-8"},
            )

        exc_name = html.escape(type(exc).__name__)
        exc_msg = html.escape(str(exc))
        trace_text = html.escape(traceback.format_exc())

        debug_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{exc_name} - PyVLara Debug</title>
    <style>
        body {{ font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 2rem; }}
        .header {{ background: #ef4444; padding: 1.5rem; border-radius: 10px; margin-bottom: 1.5rem; }}
        .header small {{ text-transform: uppercase; letter-spacing: 0.08em; opacity: 0.9; font-weight: 700; }}
        .header h1 {{ margin: 0.4rem 0 0; font-size: 1.4rem; }}
        .trace {{ background: #1e293b; border: 1px solid #334155; padding: 1.5rem; border-radius: 10px; overflow-x: auto; font-family: ui-monospace, monospace; font-size: 0.9rem; line-height: 1.6; color: #e2e8f0; }}
    </style>
</head>
<body>
    <div class="header">
        <small>{exc_name}</small>
        <h1>{exc_msg}</h1>
    </div>
    <pre class="trace">{trace_text}</pre>
</body>
</html>"""
        return Response(debug_html, status=500, headers={"Content-Type": "text/html; charset=utf-8"})