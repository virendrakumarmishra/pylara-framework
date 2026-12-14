from pylara.Database.Schema import Schema, Blueprint


def up():
    def build(table: Blueprint):
        table.id()
        # Add your columns here, e.g. table.string("title")
        table.timestamps()

    Schema.create("posts", build)


def down():
    Schema.drop_if_exists("posts")
