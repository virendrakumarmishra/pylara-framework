import fnmatch
import secrets
from pyvlara.Http.Response import Response
from pyvlara.Session.SessionManager import SessionManager
from pyvlara.Support.helpers import app


class CsrfTokenMismatchException(Exception):
    pass


class StartSession:
    def handle(self, request, next_handler):
        session_mgr = app(SessionManager)
        cookie_id = request.cookie(SessionManager.COOKIE_NAME)
        session_mgr.start(cookie_id)

        response = next_handler(request)
        if not isinstance(response, Response):
            response = Response(response)

        session_mgr.save()
        response.set_cookie(
            SessionManager.COOKIE_NAME,
            session_mgr.id,
            max_age=session_mgr.lifetime_seconds,
        )
        return response


class VerifyCsrfToken:
    except_uris: list[str] = ["/api/*"]
    READ_METHODS = {"GET", "HEAD", "OPTIONS"}

    def handle(self, request, next_handler):
        if self._is_reading(request) or self._in_except_array(request):
            return next_handler(request)

        session_mgr = app(SessionManager)
        session_token = session_mgr.token()
        request_token = self._get_token_from_request(request)

        if (
            not isinstance(request_token, str)
            or not secrets.compare_digest(session_token, request_token)
        ):
            return Response(
                {
                    "error": "TokenMismatchException",
                    "message": "CSRF token mismatch.",
                },
                status=419,
            )

        return next_handler(request)

    def _is_reading(self, request) -> bool:
        return request.method in self.READ_METHODS

    def _in_except_array(self, request) -> bool:
        path = request.path.lstrip("/")
        for pattern in self.except_uris:
            clean = pattern.lstrip("/")
            if fnmatch.fnmatch(path, clean):
                return True
        return False

    def _get_token_from_request(self, request) -> str | None:
        return request.input("_token") or request.header("X-CSRF-TOKEN")