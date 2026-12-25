from pyvlara.Validation.FormRequest import FormRequest


class StoreUserRequest(FormRequest):
    def authorize(self) -> bool:
        return True

    def rules(self) -> dict[str, str | list[str]]:
        return {
            "name": "required|string|min:3|max:100",
            "email": "required|email",
            "password": "required|string|min:6|confirmed",
        }