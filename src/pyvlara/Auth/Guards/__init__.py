import importlib
from pyvlara.Auth.Hash import Hash


def resolve_user_model(app, model_ref=None):
    """Resolve a user model class from an argument, config, or dotted import path."""
    if model_ref is None:
        from pyvlara.Support.helpers import config

        model_ref = config("auth.providers.users.model")
    if isinstance(model_ref, str) and "." in model_ref:
        mod_path, cls_name = model_ref.rsplit(".", 1)
        return getattr(importlib.import_module(mod_path), cls_name)
    return model_ref


def verify_credentials(credentials: dict, model_cls):
    email = credentials.get("email")
    password = credentials.get("password")
    if not email or not password or model_cls is None:
        return None
    user = model_cls.where("email", email).first()
    if not user:
        return None
    stored = getattr(user, "password", None)
    if not stored or not Hash.check(password, stored):
        return None
    return user
