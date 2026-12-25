from pyvlara.Database.Schema import Blueprint, Schema


def up():
    def build(table: Blueprint):
        table.id()
        table.string("key_hash", 64).unique()
        table.text("cache_key")
        table.text("payload")
        table.float("expires_at").nullable()

    Schema.create("cache_entries", build)


def down():
    Schema.drop_if_exists("cache_entries")
