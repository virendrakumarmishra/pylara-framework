from app.Events.UserRegistered import UserRegistered
from app.Http.Controllers.Controller import Controller
from app.Http.Requests.StoreUserRequest import StoreUserRequest
from app.Models.User import User
from pyvlara.Auth.Hash import Hash
from pyvlara.Http.Response import Response
from pyvlara.Support.Facades.Event import Event


class UserController(Controller):
    def index(self):
        return self.json({"users": User.all()})

    def show(self, user: str):
        found = User.find(user)
        if not found:
            return Response({"error": "User not found"}, status=404)
        return self.json({"user": found})

    def store(self, request: StoreUserRequest):
        data = request.validated()
        user = User.create({
            "name": data["name"],
            "email": data["email"],
            "password": Hash.make(data["password"]),
        })
        Event.dispatch(UserRegistered(user))
        return self.json(
            {"message": "User created successfully.", "user": user},
            status=201,
        )
