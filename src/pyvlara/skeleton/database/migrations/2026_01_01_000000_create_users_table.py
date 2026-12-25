from pyvlara.Database.Schema import Schema, Blueprint


def up():
    def build(table: Blueprint):
        table.id()
        table.string("name")
        table.string("email").unique()
        table.string("password")
        table.timestamps()

    Schema.create("users", build)


def down():
    Schema.drop_if_exists("users")