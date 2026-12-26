# pyvlara-framework/src/pyvlara/Console/Installer.py
import base64
from importlib.resources import as_file, files
from pathlib import Path
import re
import secrets
import shutil
import sys


def main(argv: list[str] = None):
    args = argv if argv is not None else sys.argv[1:]

    if not args or args[0] in ("-h", "--help", "list"):
        print("PyVLara Installer 0.1.0\n")
        print("Usage:")
        print("  pyvlara new <project-name>    Create a new PyVLara application with Laravel structure")
        return

    if args[0] == "new":
        if len(args) < 2:
            print("\n   ERROR  Please specify a project name: pyvlara new my-app\n")
            sys.exit(1)
        create_project(args[1])
    else:
        print(f"\n   ERROR  Unknown command \"{args[0]}\". Run `pyvlara --help` for usage.\n")
        sys.exit(1)


def create_project(project_name: str) -> None:
    target_dir = Path.cwd() / project_name
    if target_dir.exists() and any(target_dir.iterdir()):
        print(f"\n   ERROR  Application directory [{project_name}] already exists and is not empty!\n")
        sys.exit(1)

    print(f"\n   INFO  Crafting application [{project_name}]...\n")

    skeleton_ref = files("pyvlara").joinpath("skeleton")
    with as_file(skeleton_ref) as skeleton_path:
        if not skeleton_path.exists():
            print("   ERROR  Starter skeleton not found inside pyvlara package.\n")
            sys.exit(1)

        shutil.copytree(
            skeleton_path,
            target_dir,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.cache", "*.log", ".venv", "*.sqlite", ".git"),
        )

    project_slug = re.sub(
        r"[^A-Za-z0-9._-]+",
        "-",
        Path(project_name).name,
    ).strip("._-") or "pyvlara-app"
    project_config = target_dir / "pyproject.toml"
    if project_config.exists():
        project_text = project_config.read_text(encoding="utf-8")
        project_config.write_text(
            project_text.replace("{{ project_name }}", project_slug),
            encoding="utf-8",
        )

    # Ensure empty runtime directories exist (wheels skip empty folders)
    for empty_dir in [
        "app/Console/Commands",
        "bootstrap/cache",
        "database/seeders",
        "public/css",
        "public/js",
        "public/storage",
        "resources/css",
        "resources/js",
        "resources/lang",
        "storage/app/public",
        "storage/framework/cache",
        "storage/framework/sessions",
        "storage/framework/views",
        "storage/logs",
        "tests/Feature",
        "tests/Unit",
    ]:
        (target_dir / empty_dir).mkdir(parents=True, exist_ok=True)

    # Copy .env.example -> .env and generate APP_KEY
    env_example = target_dir / ".env.example"
    env_file = target_dir / ".env"
    if env_example.exists():
        env_text = env_example.read_text(encoding="utf-8")
    else:
        env_text = (
            'APP_NAME="PyVLara"\n'
            "APP_ENV=local\n"
            "APP_KEY=\n"
            "APP_DEBUG=true\n"
            "APP_URL=http://127.0.0.1:8000\n\n"
            "DB_CONNECTION=sqlite\n"
            "DB_DATABASE=database/database.sqlite\n"
        )

    app_key = "base64:" + base64.b64encode(secrets.token_bytes(32)).decode("ascii")
    if re.search(r"^APP_KEY=.*$", env_text, flags=re.MULTILINE):
        env_text = re.sub(r"^APP_KEY=.*$", f"APP_KEY={app_key}", env_text, flags=re.MULTILINE)
    else:
        env_text = env_text.rstrip() + f"\nAPP_KEY={app_key}\n"

    env_file.write_text(env_text, encoding="utf-8")

    print("   INFO  Application ready! Build something amazing.\n")
    print("  Next steps:")
    print(f"    cd {project_name}")
    print("    python artisan migrate")
    print("    python artisan serve\n")