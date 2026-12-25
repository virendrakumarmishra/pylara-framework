# pyvlara-framework/src/pyvlara/Http/Controller.py
from pyvlara.Http.Response import Response


class Controller:
    """Base controller class for all application controllers."""

    def json(self, data, status: int = 200) -> Response:
        return Response(data, status=status)

    def response(self, content="", status: int = 200, headers: dict = None) -> Response:
        return Response(content, status=status, headers=headers)