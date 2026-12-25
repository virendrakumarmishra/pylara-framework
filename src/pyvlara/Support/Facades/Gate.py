from pyvlara.Auth.Access.Gate import Gate as GateManager


class Gate:
    """Static facade for PyVLara's Gate & Policy authorization manager."""

    @staticmethod
    def _gate() -> GateManager:
        from pyvlara.Support.helpers import app

        return app(GateManager)

    @classmethod
    def define(cls, ability: str, callback) -> None:
        cls._gate().define(ability, callback)

    @classmethod
    def before(cls, callback) -> None:
        cls._gate().before(callback)

    @classmethod
    def policy(cls, model_cls: type, policy_cls) -> None:
        cls._gate().policy(model_cls, policy_cls)

    @classmethod
    def allows(cls, ability: str, *args, user=None) -> bool:
        return cls._gate().allows(ability, *args, user=user)

    @classmethod
    def denies(cls, ability: str, *args, user=None) -> bool:
        return cls._gate().denies(ability, *args, user=user)

    @classmethod
    def authorize(cls, ability: str, *args, user=None, message: str = "This action is unauthorized.") -> None:
        cls._gate().authorize(ability, *args, user=user, message=message)
