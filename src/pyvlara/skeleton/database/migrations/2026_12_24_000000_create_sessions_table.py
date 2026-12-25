from pyvlara.Database.Schema import Blueprint, Schema


def up():
    def build(table: Blueprint):
        table.id()
        table.string("session_id", 40).unique()
        table.text("payload")
        table.integer("last_activity")

    Schema.create("sessions", build)


def down():
    Schema.drop_if_exists("sessions")
