# # my-test-app/app/Http/Controllers/UserController.py
# from app.Http.Controllers.Controller import Controller
# from pylara.Http.Request import Request
# from pylara.Support.helpers import route
# from pylara.Support.helpers import view


# class UserController(Controller):
#     def index(self):
#         return self.json({
#             "users": [
#                 {"id": 1, "name": "Taylor----", "profile_url": route("users.show", user=1)},
#                 {"id": 2, "name": "Abigail", "profile_url": route("users.show", user=2)},
#             ]
#         })

#     def show(self, request: Request, user: str):
#         print(request)
#         return self.json({
#             "id": user,
#             "name": "Taylor vire" if user == "1" else "Guest",
#             "requested_via": request.path,
#         })

#     def test(self):
#         return view(
#             "welcome",
#             {
#                 "developer": "PyLara Creator",
#                 "features": [
#                     "Loaded cleanly from HomeController",
#                     "Service Container & Auto-Wiring",
#                     "Dot-Notation Config & .env",
#                     "Template Inheritance & Bytecode Caching",
#                 ],
#             },
#         )

#         # users = [
#         #         {"id": 1, "name": "Taylor"},
#         #         {"id": 2, "name": "Abigail"},
#         #     ]
#         #     # Automatically resolves resources/views/users/index.html
#         #     return view("users.index", {"users": users})


from app.Http.Controllers.Controller import Controller
from app.Http.Requests.StoreUserRequest import StoreUserRequest
from app.Models.User import User
from pylara.Http.Response import Response


class UserController(Controller):
    def index(self):
        return self.json({"users": User.all()})

    def store(self, request: StoreUserRequest):
        user = User.create(request.validated())
        return self.json({"message": "User created", "user": user}, status=201)

    def show(self, user: str):
        found = User.find(user)
        if not found:
            return Response({"error": "User not found"}, status=404)
        return self.json({"user": found})