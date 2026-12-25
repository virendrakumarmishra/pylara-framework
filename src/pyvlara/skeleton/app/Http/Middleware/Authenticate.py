from pyvlara.Http.RedirectResponse import RedirectResponse
from pyvlara.Http.Request import Request
from pyvlara.Http.Response import Response
from pyvlara.Support.Facades.Auth import Auth


class Authenticate:
    """Verify the authenticated user via the configured guard (session or token)."""

    def __init__(self, guard: str | None = None):
        self.guard = guard

    def handle(self, request: Request, next_handler):
        if not Auth.guard(self.guard).check():
            if request.path.startswith("/api") or request.wants_json():
                return Response({"error": "Unauthenticated."}, status=401)
            return RedirectResponse("/login")
        return next_handler(request)
