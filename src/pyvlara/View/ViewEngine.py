# pyvlara-framework/src/pyvlara/View/ViewEngine.py
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, FileSystemBytecodeCache, select_autoescape
from markupsafe import Markup
from pyvlara.Http.Response import Response


class ViewEngine:
    def __init__(self, views_path: Path, cache_path: Path, debug: bool = True):
        self.views_path = Path(views_path)
        self.cache_path = Path(cache_path)
        self.cache_path.mkdir(parents=True, exist_ok=True)

        self.env = Environment(
            loader=FileSystemLoader(str(self.views_path)),
            bytecode_cache=FileSystemBytecodeCache(
                directory=str(self.cache_path),
                pattern="__pyvlara_view_%s.cache",
            ),
            autoescape=select_autoescape(["html", "xml"]),
            auto_reload=debug,
        )

        # Register Laravel-like global helpers inside all templates
        from pyvlara.Support.helpers import config, env, route, session

        self.env.globals.update({
            "config": config,
            "env": env,
            "route": route,
            "session": session,
            "csrf_token": lambda: session().token(),
            "csrf_field": lambda: Markup(
                f'<input type="hidden" name="_token" value="{session().token()}">'
            ),
        })

    def render(self, view_name: str, data: dict = None, status: int = 200) -> Response:
        """Render a template using Laravel dot notation (e.g., 'users.index' -> 'users/index.html')."""
        template_file = self._resolve_template_name(view_name)
        template = self.env.get_template(template_file)
        html = template.render(**(data or {}))
        return Response(html, status=status, headers={"Content-Type": "text/html; charset=utf-8"})

    @staticmethod
    def _resolve_template_name(view_name: str) -> str:
        if view_name.endswith(".html"):
            return view_name
        return view_name.replace(".", "/") + ".html"