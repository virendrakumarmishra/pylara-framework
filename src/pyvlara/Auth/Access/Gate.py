import inspect
from pyvlara.Validation.FormRequest import AuthorizationException


class Gate:
    """Laravel-inspired Gate & Policy authorization manager."""

    def __init__(self, app):
        self.app = app
        self._abilities: dict[str, callable] = {}
        self._policies: dict[type, type | object] = {}
        self._before_callbacks: list[callable] = []

    def define(self, ability: str, callback) -> None:
        self._abilities[ability] = callback

    def before(self, callback) -> None:
        self._before_callbacks.append(callback)

    def policy(self, model_cls: type, policy_cls) -> None:
        self._policies[model_cls] = policy_cls

    def _current_user(self):
        from pyvlara.Auth.AuthManager import AuthManager

        try:
            return self.app.make(AuthManager).user()
        except Exception:
            return None

    def _resolve_policy(self, target):
        target_cls = target if inspect.isclass(target) else type(target)
        policy = self._policies.get(target_cls)
        if policy is None:
            return None
        return self.app.make(policy) if inspect.isclass(policy) else policy

    def _evaluate(self, user, ability: str, *args) -> bool:
        for cb in self._before_callbacks:
            res = cb(user, ability, *args)
            if res is not None:
                return bool(res)

        if ability in self._abilities:
            return bool(self._abilities[ability](user, *args))

        if args:
            policy = self._resolve_policy(args[0])
            if policy is not None:
                if hasattr(policy, "before"):
                    pre = policy.before(user, ability)
                    if pre is not None:
                        return bool(pre)
                method = getattr(policy, ability, None)
                if callable(method):
                    return bool(method(user, *args))

        return False

    def allows(self, ability: str, *args, user=None) -> bool:
        actor = self._current_user() if user is None else user
        return self._evaluate(actor, ability, *args)

    def denies(self, ability: str, *args, user=None) -> bool:
        return not self.allows(ability, *args, user=user)

    def authorize(self, ability: str, *args, user=None, message: str = "This action is unauthorized.") -> None:
        if not self.allows(ability, *args, user=user):
            raise AuthorizationException(message)
