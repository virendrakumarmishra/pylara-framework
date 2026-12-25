from pyvlara.Database.Model import Model


class User(Model):
    table = "users"
    fillable = ["name", "email", "password"]
    hidden = ["password"]