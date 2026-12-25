from pyvlara.Database.Schema import Schema, Blueprint


def up():
    def build_jobs(table: Blueprint):
        table.id()
        table.string("queue").default("default")
        table.text("payload")
        table.integer("attempts").default(0)
        table.integer("reserved_at").nullable()
        table.integer("available_at")
        table.integer("created_at")

    def build_failed_jobs(table: Blueprint):
        table.id()
        table.string("connection")
        table.string("queue")
        table.text("payload")
        table.text("exception")
        table.string("failed_at")

    Schema.create("jobs", build_jobs)
    Schema.create("failed_jobs", build_failed_jobs)


def down():
    Schema.drop_if_exists("jobs")
