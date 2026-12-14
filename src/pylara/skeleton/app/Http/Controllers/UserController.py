
from app.Http.Controllers.Controller import Controller
from app.Http.Requests.StoreUserRequest import StoreUserRequest
from app.Models.User import User
from pylara.Http.Response import Response


class UserController(Controller):
    def index(self):
        pass