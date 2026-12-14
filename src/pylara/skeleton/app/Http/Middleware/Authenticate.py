from pylara.Http.Request import Request
from pylara.Http.Response import Response


class Authenticate:
    def handle(self, request: Request, next_handler):
        token = request.header("Authorization") or request.input("token")
        if not token:
            return Response({"error": "Unauthenticated."}, status=401)
        return next_handler(request)