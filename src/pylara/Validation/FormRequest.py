# pylara-framework/src/pylara/Validation/FormRequest.py
from pylara.Http.Request import Request
from pylara.Validation.Validator import Validator


class AuthorizationException(Exception):
    """Raised when FormRequest.authorize() returns False."""

    def __init__(self, message: str = "This action is unauthorized."):
        super().__init__(message)
        self.message = message


class FormRequest(Request):
    """Base class for Laravel-style Form Request validation objects."""

    def __init__(self, base_request: Request):
        super().__init__(base_request.environ)
        self.query = dict(base_request.query)
        self.headers = dict(base_request.headers)
        self._body = dict(base_request._body)
        self._validated_data: dict = {}

    def authorize(self) -> bool:
        """Determine if the user is authorized to make this request."""
        return True

    def rules(self) -> dict[str, str | list[str]]:
        """Return the validation rules that apply to the request."""
        return {}

    def validate_resolved(self) -> None:
        if not self.authorize():
            raise AuthorizationException()

        validator = Validator(self.all(), self.rules())
        self._validated_data = validator.validate()

    def validated(self, key: str = None, default=None):
        """Retrieve all validated input data or a single validated key."""
        if key is None:
            return dict(self._validated_data)
        return self._validated_data.get(key, default)