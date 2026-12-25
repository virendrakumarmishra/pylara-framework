# pyvlara-framework/src/pyvlara/Console/Artisan.py
import base64
from datetime import datetime
from importlib.resources import files
import importlib.util
import inspect
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path
from wsgiref.simple_server import make_server


class Artisan:
    def __init__(self, app):
        self.app = app

    def handle(self, argv: list[str]):
        command = argv[1] if len(argv) > 1 else "list"
        args = argv[2:]

        commands = {
            "serve": lambda: self.serve(args),
            "migrate": self.migrate,
            "migrate:rollback": lambda: self.migrate_rollback(args),
            "migrate:reset": self.migrate_reset,
            "migrate:refresh": lambda: self.migrate_refresh(args),
            "migrate:fresh": lambda: self.migrate_fresh(args),
            "migrate:status": self.migrate_status,
            "make:migration": lambda: self.make_migration(args),
            "make:controller": lambda: self.make_controller(args),
            "make:model": lambda: self.make_model(args),
            "make:request": lambda: self.make_request(args),
            "make:middleware": lambda: self.make_middleware(args),
            "make:job": lambda: self.make_job(args),
            "make:command": lambda: self.make_command(args),
            "queue:table": self.queue_table,
            "queue:work": lambda: self.queue_work(args),
            "cache:clear": self.cache_clear,
            "session:prune": self.session_prune,
            "key:generate": self.key_generate,
            "route:list": self.route_list,
            "schedule:run": self.schedule_run,
            "schedule:list": self.schedule_list,
            "make:test": lambda: self.make_test(args),
            "test": lambda: self.run_tests(args),
            "make:seeder": lambda: self.make_seeder(args),
            "make:factory": lambda: self.make_factory(args),
            "db:seed": lambda: self.db_seed(args),
            "make:mail": lambda: self.make_mail(args),
        }

        if command in commands:
            commands[command]()
            return

        custom_commands = self._discover_commands()
        if command in custom_commands:
            cmd_instance = custom_commands[command]
            try:
                cmd_instance.parse_input(args)
                cmd_instance.handle()
            except ValueError as exc:
                print(f"\n   ERROR  {exc}\n")
            return

        if command not in ("list", "--help", "-h"):
            print(f"\n   ERROR  Command \"{command}\" is not defined.\n")
        self.list_commands(custom_commands)

    # -------------------------------------------------------------------------
    # Stub & Scaffolding Generators
    # -------------------------------------------------------------------------

    @staticmethod
    def _render_stub(stub_name: str, replacements: dict[str, str]) -> str:
        content = files("pyvlara.stubs").joinpath(stub_name).read_text(encoding="utf-8")
        for key, value in replacements.items():
            content = content.replace(f"{{{{ {key} }}}}", value)
        return content

    def _write_generated_file(self, relative_path: str, content: str, label: str, force: bool = False) -> bool:
        target = self.app.base_path(relative_path)
        if target.exists() and not force:
            print(f"\n   ERROR  {label} [{relative_path}] already exists. Use --force to overwrite.\n")
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        print(f"\n   INFO  {label} [{relative_path}] created successfully.")
        return True

    def make_controller(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:controller PostController [--resource|-r] [--api] [--force]\n")
            return

        name = args[0].strip()
        flags = set(args[1:])
        force = "--force" in flags
        is_api = "--api" in flags
        is_resource = "--resource" in flags or "-r" in flags

        # Derive singular route parameter name (e.g., PostController -> post)
        base = re.sub(r"Controller$", "", name) or "item"
        singular = base[:-1].lower() if base.lower().endswith("s") and len(base) > 1 else base.lower()

        if is_api:
            stub = "controller.api.stub"
        elif is_resource:
            stub = "controller.resource.stub"
        else:
            stub = "controller.stub"

        content = self._render_stub(stub, {"class_name": name, "param_name": singular})
        self._write_generated_file(f"app/Http/Controllers/{name}.py", content, "Controller", force=force)
        print()

    def make_model(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:model Post [-m] [-c] [-r] [-mcr] [--force]\n")
            return

        name = args[0].strip()
        raw_flags = args[1:]
        force = "--force" in raw_flags

        # Parse combined short flags like -mcr, -mc, -mr
        short_chars = set()
        for flag in raw_flags:
            if flag.startswith("-") and not flag.startswith("--"):
                short_chars.update(flag[1:])

        with_migration = "--migration" in raw_flags or "m" in short_chars or "a" in short_chars
        with_resource = "--resource" in raw_flags or "r" in short_chars or "a" in short_chars
        with_controller = "--controller" in raw_flags or "c" in short_chars or with_resource

        snake_singular = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
        table_name = snake_singular if snake_singular.endswith("s") else f"{snake_singular}s"

        content = self._render_stub("model.stub", {"class_name": name, "table_name": table_name})
        self._write_generated_file(f"app/Models/{name}.py", content, "Model", force=force)

        if with_migration:
            self.make_migration([f"create_{table_name}_table"])

        if with_controller:
            ctrl_args = [f"{name}Controller"]
            if with_resource:
                ctrl_args.append("--resource")
            if force:
                ctrl_args.append("--force")
            self.make_controller(ctrl_args)
        else:
            print()

    def make_request(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:request StorePostRequest [--force]\n")
            return

        name = args[0].strip()
        force = "--force" in args[1:]
        content = self._render_stub("request.stub", {"class_name": name})
        self._write_generated_file(f"app/Http/Requests/{name}.py", content, "Request", force=force)
        print()

    def make_middleware(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:middleware CheckRole [--force]\n")
            return

        name = args[0].strip()
        force = "--force" in args[1:]
        content = self._render_stub("middleware.stub", {"class_name": name})
        self._write_generated_file(f"app/Http/Middleware/{name}.py", content, "Middleware", force=force)
        print()

    def make_job(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:job SendWelcomeEmail [--force]\n")
            return

        name = args[0].strip()
        force = "--force" in args[1:]
        content = self._render_stub("job.stub", {"class_name": name})
        self._write_generated_file(f"app/Jobs/{name}.py", content, "Job", force=force)
        print()

    def make_command(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:command SyncUsers [--command=users:sync] [--force]\n")
            return

        name = args[0].strip()
        flags = args[1:]
        force = "--force" in flags

        # Derive default command signature (e.g., SyncUsers -> app:sync-users)
        snake = re.sub(r"(?<!^)(?=[A-Z])", "-", name).lower()
        command_name = f"app:{snake}"
        for flag in flags:
            if flag.startswith("--command="):
                command_name = flag.split("=", 1)[1].strip()

        content = self._render_stub(
            "command.stub",
            {"class_name": name, "command_name": command_name},
        )
        self._write_generated_file(f"app/Console/Commands/{name}.py", content, "Command", force=force)
        print()

    def _discover_commands(self) -> dict[str, object]:
        """Auto-discover Command subclasses in app/Console/Commands/."""
        from pyvlara.Console.Command import Command

        discovered: dict[str, object] = {}
        commands_dir = self.app.base_path("app/Console/Commands")
        if not commands_dir.exists():
            return discovered

        for file_path in sorted(commands_dir.glob("*.py")):
            if file_path.name.startswith("_"):
                continue
            module_name = f"app.Console.Commands.{file_path.stem}"
            spec = importlib.util.spec_from_file_location(module_name, str(file_path))
            if not spec or not spec.loader:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            for _, obj in inspect.getmembers(module, inspect.isclass):
                if (
                    issubclass(obj, Command)
                    and obj is not Command
                    and obj.__module__ == module_name
                ):
                    instance = obj(self.app)
                    if instance.name:
                        discovered[instance.name] = instance

        return discovered

    def make_migration(self, args: list[str]):
        if not args or args[0].startswith("--"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:migration create_posts_table [--create=posts] [--table=posts]\n")
            return

        raw_name = args[0].strip()
        snake_name = re.sub(r"(?<!^)(?=[A-Z])", "_", raw_name).lower().replace("-", "_")

        create_table = None
        alter_table = None

        for arg in args[1:]:
            if arg.startswith("--create="):
                create_table = arg.split("=", 1)[1].strip()
            elif arg.startswith("--table="):
                alter_table = arg.split("=", 1)[1].strip()

        if not create_table and not alter_table:
            match = re.match(r"^create_(.+)_table$", snake_name)
            if match:
                create_table = match.group(1)

        timestamp = datetime.now().strftime("%Y_%m_%d_%H%M%S")
        filename = f"{timestamp}_{snake_name}.py"

        migrations_dir = self.app.base_path("database/migrations")
        migrations_dir.mkdir(parents=True, exist_ok=True)
        target_path = migrations_dir / filename

        content = self._build_migration_stub(create_table=create_table, alter_table=alter_table)
        target_path.write_text(content, encoding="utf-8")

        print(f"\n   INFO  Migration [database/migrations/{filename}] created successfully.\n")

    @staticmethod
    def _build_migration_stub(create_table: str | None = None, alter_table: str | None = None) -> str:
        if create_table:
            return (
                "from pyvlara.Database.Schema import Schema, Blueprint\n\n\n"
                "def up():\n"
                "    def build(table: Blueprint):\n"
                "        table.id()\n"
                "        # Add your columns here, e.g. table.string(\"title\")\n"
                "        table.timestamps()\n\n"
                f"    Schema.create(\"{create_table}\", build)\n\n\n"
                "def down():\n"
                f"    Schema.drop_if_exists(\"{create_table}\")\n"
            )

        if alter_table:
            return (
                "from pyvlara.Database.Schema import Schema, Blueprint\n\n\n"
                "def up():\n"
                "    def build(table: Blueprint):\n"
                "        # Add or drop columns, e.g. table.string(\"bio\").nullable()\n"
                "        pass\n\n"
                f"    Schema.table(\"{alter_table}\", build)\n\n\n"
                "def down():\n"
                "    def build(table: Blueprint):\n"
                "        # Reverse column changes, e.g. table.drop_column(\"bio\")\n"
                "        pass\n\n"
                f"    Schema.table(\"{alter_table}\", build)\n"
            )

        return (
            "from pyvlara.Database.Schema import Schema, Blueprint\n\n\n"
            "def up():\n"
            "    # Run the migrations.\n"
            "    pass\n\n\n"
            "def down():\n"
            "    # Reverse the migrations.\n"
            "    pass\n"
        )

    def make_mail(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:mail WelcomeMail [--force]\n")
            return

        name = args[0].strip()
        force = "--force" in args[1:]
        content = self._render_stub("mail.stub", {"class_name": name})
        self._write_generated_file(f"app/Mail/{name}.py", content, "Mailable", force=force)
        print()

    # -------------------------------------------------------------------------
    # Utility, Queue & Database Commands
    # -------------------------------------------------------------------------

    def queue_table(self):
        """Generate a migration for the jobs and failed_jobs tables."""
        timestamp = datetime.now().strftime("%Y_%m_%d_%H%M%S")
        filename = f"{timestamp}_create_jobs_tables.py"
        migrations_dir = self.app.base_path("database/migrations")
        migrations_dir.mkdir(parents=True, exist_ok=True)
        target_path = migrations_dir / filename

        content = (
            "from pyvlara.Database.Schema import Schema, Blueprint\n\n\n"
            "def up():\n"
            "    def build_jobs(table: Blueprint):\n"
            "        table.id()\n"
            "        table.string(\"queue\").default(\"default\")\n"
            "        table.text(\"payload\")\n"
            "        table.integer(\"attempts\").default(0)\n"
            "        table.integer(\"reserved_at\").nullable()\n"
            "        table.integer(\"available_at\")\n"
            "        table.integer(\"created_at\")\n\n"
            "    def build_failed_jobs(table: Blueprint):\n"
            "        table.id()\n"
            "        table.string(\"connection\")\n"
            "        table.string(\"queue\")\n"
            "        table.text(\"payload\")\n"
            "        table.text(\"exception\")\n"
            "        table.string(\"failed_at\")\n\n"
            "    Schema.create(\"jobs\", build_jobs)\n"
            "    Schema.create(\"failed_jobs\", build_failed_jobs)\n\n\n"
            "def down():\n"
            "    Schema.drop_if_exists(\"failed_jobs\")\n"
            "    Schema.drop_if_exists(\"jobs\")\n"
        )
        target_path.write_text(content, encoding="utf-8")
        print(f"\n   INFO  Migration [database/migrations/{filename}] created successfully.\n")

    def queue_work(self, args: list[str]):
        """Start processing jobs from the queue."""
        from pyvlara.Queue.QueueManager import QueueManager
        from pyvlara.Queue.Worker import Worker

        queue_name = "default"
        sleep_sec = 1.0
        once = "--once" in args

        for arg in args:
            if arg.startswith("--queue="):
                queue_name = arg.split("=", 1)[1].strip()
            elif arg.startswith("--sleep="):
                sleep_sec = float(arg.split("=", 1)[1])

        worker = Worker(self.app.make(QueueManager))
        worker.work(queue=queue_name, sleep=sleep_sec, once=once)

    def cache_clear(self):
        """Clear entries from the default cache store."""
        from pyvlara.Cache.CacheManager import CacheManager
        from pyvlara.Support.Facades.Cache import Cache

        store_name = self.app.make(CacheManager).default_store_name()
        count = Cache.clear()
        print(f"\n   INFO  Cleared {count} entries from cache store [{store_name}].\n")

    def session_prune(self):
        count = self.app.make_session_manager().prune_expired()
        print(f"\n   INFO  Pruned {count} expired sessions.\n")

    def key_generate(self):
        """Generate a cryptographically secure 32-byte base64 APP_KEY and write it to .env."""
        self.generate_app_key(self.app.base_path(".env"))

    @staticmethod
    def generate_app_key(env_path: Path):
        """Generate or replace APP_KEY without bootstrapping the application."""
        key = "base64:" + base64.b64encode(secrets.token_bytes(32)).decode("ascii")

        if not env_path.exists():
            example_path = env_path.with_name(".env.example")
            if example_path.exists():
                env_path.write_text(example_path.read_text(encoding="utf-8"), encoding="utf-8")
            else:
                env_path.parent.mkdir(parents=True, exist_ok=True)
                env_path.write_text(f"APP_KEY={key}\n", encoding="utf-8")
                print(f"\n   INFO  Application key [{key}] set successfully.\n")
                return

        text = env_path.read_text(encoding="utf-8")
        if re.search(r"^APP_KEY=.*$", text, flags=re.MULTILINE):
            text = re.sub(r"^APP_KEY=.*$", f"APP_KEY={key}", text, flags=re.MULTILINE)
        else:
            text = text.rstrip() + f"\nAPP_KEY={key}\n"

        env_path.write_text(text, encoding="utf-8")
        print(f"\n   INFO  Application key [{key}] set successfully.\n")

    def route_list(self):
        """Display all registered routes in a clean Laravel-style table."""
        from pyvlara.Routing.Router import Router

        router = self.app.make(Router)
        if not router.routes:
            print("\n   INFO  Your application doesn't have any routes.\n")
            return

        print()
        for r in router.routes:
            if isinstance(r.action, tuple):
                action_label = f"{r.action[0].__name__}@{r.action[1]}"
            else:
                action_label = "Closure"
            name_label = f" ({r._name})" if r._name else ""
            print(f"  {r.method:<7} {r.uri:<28} {action_label}{name_label}")
        print()

    def _migrator(self):
        from pyvlara.Database.Connection import Connection
        from pyvlara.Database.Schema import Migrator

        return Migrator(
            connection=self.app.make(Connection),
            migrations_path=self.app.base_path("database/migrations"),
        )

    @staticmethod
    def _parse_step_option(args: list[str]) -> int | None:
        for arg in args:
            if arg.startswith("--step="):
                return int(arg.split("=", 1)[1])
        return None

    def migrate(self):
        ran = self._migrator().run()
        if not ran:
            print("\n   INFO  Nothing to migrate.\n")
        else:
            print("\n   INFO  Running migrations.\n")
            for name in ran:
                print(f"  {name} ............................................ DONE")
            print()

    def migrate_rollback(self, args: list[str]):
        step = self._parse_step_option(args)
        rolled_back = self._migrator().rollback(step=step)
        if not rolled_back:
            print("\n   INFO  Nothing to rollback.\n")
        else:
            print("\n   INFO  Rolling back migrations.\n")
            for name in rolled_back:
                print(f"  {name} ............................................ DONE")
            print()

    def migrate_reset(self):
        rolled_back = self._migrator().reset()
        if not rolled_back:
            print("\n   INFO  Nothing to reset.\n")
        else:
            print("\n   INFO  Rolling back all migrations.\n")
            for name in rolled_back:
                print(f"  {name} ............................................ DONE")
            print()

    def migrate_refresh(self, args: list[str]):
        step = self._parse_step_option(args)
        migrator = self._migrator()
        rolled_back = migrator.rollback(step=step) if step is not None else migrator.reset()
        if rolled_back:
            print("\n   INFO  Rolling back migrations.\n")
            for name in rolled_back:
                print(f"  {name} ............................................ DONE")

        ran = migrator.run()
        if ran:
            print("\n   INFO  Running migrations.\n")
            for name in ran:
                print(f"  {name} ............................................ DONE")
        elif not rolled_back:
            print("\n   INFO  Nothing to refresh.")
        print()

    def migrate_fresh(self, args: list[str] | None = None):
        args = args or []
        print("\n   INFO  Dropping all tables.")
        ran = self._migrator().fresh()
        if not ran:
            print("   INFO  Nothing to migrate.\n")
        else:
            print("   INFO  Running migrations.\n")
            for name in ran:
                print(f"  {name} ............................................ DONE")
            print()

        if "--seed" in args:
            self.db_seed()

    def migrate_status(self):
        items = self._migrator().status()
        if not items:
            print("\n   INFO  No migrations found.\n")
            return

        print()
        for item in items:
            status_label = f"[Batch {item['batch']}] Ran" if item["ran"] else "Pending"
            print(f"  {item['migration']:<52} {status_label}")
        print()

    def _load_schedule(self):
        from pyvlara.Console.Scheduling.Schedule import Schedule

        schedule = Schedule(self.app)
        kernel_path = self.app.base_path("app/Console/Kernel.py")
        if not kernel_path.exists():
            return schedule

        spec = importlib.util.spec_from_file_location("app.Console.Kernel", str(kernel_path))
        if not spec or not spec.loader:
            return schedule
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        kernel_cls = getattr(module, "Kernel", None)
        if kernel_cls:
            kernel = kernel_cls()
            if hasattr(kernel, "schedule"):
                kernel.schedule(schedule)

        return schedule

    def schedule_run(self):
        """Run all scheduled commands that are currently due."""
        due = self._load_schedule().due_events()
        if not due:
            print("\n   INFO  No scheduled commands are ready to run.\n")
            return

        print()
        for event in due:
            print(f"   INFO  Running [{event.description}] ({event.expression})")
            event.run()
        print()

    def schedule_list(self):
        """List all registered scheduled tasks and their cron expressions."""
        events = self._load_schedule().events()
        if not events:
            print("\n   INFO  No scheduled tasks have been defined.\n")
            return

        print()
        for event in events:
            print(f"  {event.expression:<15} {event.description}")
        print()

    def make_test(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:test HomePageTest [--unit] [--force]\n")
            return

        name = args[0].strip()
        flags = set(args[1:])
        force = "--force" in flags
        subdir = "Unit" if "--unit" in flags else "Feature"

        # Ensure test directories are importable Python packages
        for rel in ("tests", f"tests/{subdir}"):
            pkg_dir = self.app.base_path(rel)
            pkg_dir.mkdir(parents=True, exist_ok=True)
            init_file = pkg_dir / "__init__.py"
            if not init_file.exists():
                init_file.write_text("", encoding="utf-8")

        content = self._render_stub("test.stub", {"class_name": name})
        self._write_generated_file(f"tests/{subdir}/{name}.py", content, "Test", force=force)
        print()

    def run_tests(self, args: list[str]):
        """Discover and run tests inside tests/ using unittest."""
        import unittest

        tests_dir = self.app.base_path("tests")
        if not tests_dir.exists():
            print("\n   INFO  No [tests/] directory found.\n")
            return

        # Ensure tests/ and its subdirectories are importable
        for folder in (tests_dir, *(p for p in tests_dir.rglob("*") if p.is_dir() and p.name != "__pycache__")):
            init_file = folder / "__init__.py"
            if not init_file.exists():
                init_file.write_text("", encoding="utf-8")

        loader = unittest.TestLoader()
        suite = loader.discover(
            start_dir=str(tests_dir),
            pattern="*Test.py",
            top_level_dir=str(self.app.base_path()),
        )
        runner = unittest.TextTestRunner(verbosity=2 if "-v" in args else 1)
        result = runner.run(suite)
        if not result.wasSuccessful():
            sys.exit(1)

    def make_seeder(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:seeder UserSeeder [--force]\n")
            return

        name = args[0].strip()
        force = "--force" in args[1:]
        content = self._render_stub("seeder.stub", {"class_name": name})
        self._write_generated_file(f"database/seeders/{name}.py", content, "Seeder", force=force)
        print()

    def make_factory(self, args: list[str]):
        if not args or args[0].startswith("-"):
            print("\n   ERROR  Not enough arguments (missing: \"name\").")
            print("  Usage: python artisan make:factory UserFactory [--force]\n")
            return

        name = args[0].strip()
        force = "--force" in args[1:]
        content = self._render_stub("factory.stub", {"class_name": name})
        self._write_generated_file(f"database/factories/{name}.py", content, "Factory", force=force)
        print()

    def db_seed(self, args: list[str] | None = None):
        """Run database seeders from database/seeders/."""
        args = args or []
        class_name = "DatabaseSeeder"
        for arg in args:
            if arg.startswith("--class="):
                class_name = arg.split("=", 1)[1].strip()

        seeder_path = self.app.base_path(f"database/seeders/{class_name}.py")
        if not seeder_path.exists():
            print(f"\n   ERROR  Seeder [{class_name}] not found at [database/seeders/{class_name}.py].\n")
            return

        spec = importlib.util.spec_from_file_location(f"database.seeders.{class_name}", str(seeder_path))
        if not spec or not spec.loader:
            print(f"\n   ERROR  Could not load seeder [{class_name}].\n")
            return

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        seeder_cls = getattr(module, class_name, None)
        if seeder_cls is None:
            print(f"\n   ERROR  Class [{class_name}] not found in [database/seeders/{class_name}.py].\n")
            return

        print(f"\n   INFO  Seeding database [{class_name}].")
        seeder_cls(self.app).run()
        print("   INFO  Database seeding completed successfully.\n")

    # -------------------------------------------------------------------------
    # Development Server & Auto-Reloader
    # -------------------------------------------------------------------------

    def serve(self, args: list[str]):
        host = "127.0.0.1"
        port = 8000
        no_reload = False

        for arg in args:
            if arg.startswith("--host="):
                host = arg.split("=", 1)[1]
            elif arg.startswith("--port="):
                port = int(arg.split("=", 1)[1])
            elif arg == "--no-reload":
                no_reload = True

        if no_reload or os.environ.get("PYVLARA_RELOADER_WORKER") == "1":
            self._run_wsgi_server(host, port)
            return

        self._run_with_reloader(host, port)

    def _run_wsgi_server(self, host: str, port: int):
        try:
            with make_server(host, port, self.app) as httpd:
                httpd.serve_forever()
        except KeyboardInterrupt:
            sys.exit(0)

    def _run_with_reloader(self, host: str, port: int):
        print(f"\n   INFO  Server running on [http://{host}:{port}].")
        print("   INFO  Auto-reload enabled. Watching for file changes...\n")
        print("  Press Ctrl+C to stop the server\n")

        watch_dirs = self._get_watch_directories()
        snapshot = self._take_snapshot(watch_dirs)
        process = self._spawn_worker()

        try:
            while True:
                time.sleep(0.8)
                current_snapshot = self._take_snapshot(watch_dirs)

                if current_snapshot != snapshot:
                    changed_file = self._find_changed_file(snapshot, current_snapshot)
                    print(f"   INFO  Change detected in [{changed_file}]. Restarting server...")
                    snapshot = current_snapshot
                    self._terminate_worker(process)
                    process = self._spawn_worker()
        except KeyboardInterrupt:
            self._terminate_worker(process)
            print("\nServer stopped.")
            sys.exit(0)

    def _get_watch_directories(self) -> list[Path]:
        import pyvlara

        dirs = [self.app.base_path()]
        framework_root = Path(pyvlara.__file__).resolve().parent
        if framework_root not in dirs:
            dirs.append(framework_root)
        return dirs

    def _take_snapshot(self, directories: list[Path]) -> dict[str, float]:
        ignored_dirs = {".venv", "venv", "__pycache__", ".git", "node_modules", "storage"}
        mtimes: dict[str, float] = {}

        for base_dir in directories:
            if not base_dir.exists():
                continue
            for root, dirs, files in os.walk(base_dir):
                dirs[:] = [d for d in dirs if d not in ignored_dirs]
                for filename in files:
                    if filename.endswith((".py", ".html")) or filename == ".env":
                        full_path = os.path.join(root, filename)
                        try:
                            mtimes[full_path] = os.stat(full_path).st_mtime
                        except OSError:
                            pass
        return mtimes

    def _find_changed_file(self, old: dict[str, float], new: dict[str, float]) -> str:
        base = str(self.app.base_path())
        for path, mtime in new.items():
            if path not in old or old[path] != mtime:
                return os.path.relpath(path, base) if path.startswith(base) else os.path.basename(path)
        return "project files"

    def _spawn_worker(self) -> subprocess.Popen:
        env = os.environ.copy()
        env["PYVLARA_RELOADER_WORKER"] = "1"
        return subprocess.Popen([sys.executable, *sys.argv], env=env)

    @staticmethod
    def _terminate_worker(process: subprocess.Popen) -> None:
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()

    def list_commands(self, custom_commands: dict | None = None):
        print("PyVLara Framework 0.1.0\n")
        print("Available commands:")
        print("  serve             Serve the application on the Python development server")
        print("  migrate           Run the database migrations")
        print("  migrate:rollback  Rollback the last database migration")
        print("  migrate:reset     Rollback all database migrations")
        print("  migrate:refresh   Reset and re-run all migrations")
        print("  migrate:fresh     Drop all tables and re-run all migrations")
        print("  migrate:status    Show the status of each migration")
        print("  key:generate      Set the application key in .env")
        print("  route:list        List all registered routes")
        print("  cache:clear       Clear the default cache store")
        print("  session:prune     Remove expired sessions")
        print("  make:command      Create a new Artisan command class")
        print("  make:controller   Create a new controller class")
        print("  make:job          Create a new job class")
        print("  make:migration    Create a new migration file")
        print("  make:middleware   Create a new middleware class")
        print("  make:model        Create a new Eloquent model class")
        print("  make:request      Create a new form request class")
        print("  queue:table       Create a migration for the queue jobs tables")
        print("  queue:work        Start processing jobs on the queue")
        print("  schedule:list     List all scheduled tasks")
        print("  schedule:run      Run the scheduled commands")
        print("  make:test         Create a new test class")
        print("  test              Run the application tests")
        print("  db:seed           Seed the database with records")
        print("  make:factory      Create a new model factory class")
        print("  make:seeder       Create a new seeder class")
        print("  make:mail         Create a new mailable class")

        if custom_commands is None:
            custom_commands = self._discover_commands()
        if custom_commands:
            print("\nCustom commands:")
            for cmd_name, cmd_instance in sorted(custom_commands.items()):
                desc = getattr(cmd_instance, "description", "")
                print(f"  {cmd_name:<18} {desc}")