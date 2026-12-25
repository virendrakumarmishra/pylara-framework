from pyvlara.Auth.Guards import resolve_user_model, verify_credentials


class SessionGuard:
    """Cookie/session-based authentication guard (Laravel 'web' guard)."""

    SESSION_KEY = "_auth_user_id"

    def __init__(self, app, provider_model=None):
        self.app = app
        self._provider_model = provider_model
        self._user = None
        self._resolved = False

    def _session(self):
        from pyvlara.Session.SessionManager import SessionManager

        return self.app.make(SessionManager)

    def _model(self, model_cls=None):
        return resolve_user_model(self.app, model_cls or self._provider_model)

    def user(self):
        if self._resolved:
            return self._user
        self._resolved = True
        try:
            sess = self._session()
            user_id = sess.get(self.SESSION_KEY)
            if user_id is not None:
                model_cls = self._model()
                if model_cls is not None:
                    self._user = model_cls.find(user_id)
        except Exception:
            self._user = None
        return self._user

    def id(self):
        u = self.user()
        return getattr(u, "id", None) if u is not None else None

    def check(self) -> bool:
        return self.user() is not None

    def guest(self) -> bool:
        return not self.check()

    def login(self, user) -> None:
        sess = self._session()
        sess.put(self.SESSION_KEY, user.id)
        sess.regenerate_token()
        self._user = user
        self._resolved = True

    def login_by_id(self, user_id, model_cls=None):
        model = self._model(model_cls)
        user = model.find(user_id) if model is not None else None
        if user is not None:
            self.login(user)
        return user

    def attempt(self, credentials: dict, model_cls=None) -> bool:
        user = verify_credentials(credentials, self._model(model_cls))
        if not user:
            return False
        self.login(user)
        return True

    def logout(self) -> None:
        try:
            sess = self._session()
            sess.forget(self.SESSION_KEY)
            sess.regenerate_token()
        except Exception:
            pass
        self._user = None
        self._resolved = True

    def clear_cache(self) -> None:
        self._user = None
        self._resolved = False
