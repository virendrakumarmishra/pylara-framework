PyVLara — Installation & Usage Guide

Author: Virendra Kumar Mishra

A simple, step-by-step guide to installing PyVLara and building web applications with its Laravel-inspired workflow.

1. Prerequisites

Python 3.10 or higher installed on your system.

pip (Python package manager) available in your terminal.

2. Installation Steps

Create a Workspace Folder
Create a directory where you want to store your projects and open it in your terminal or PowerShell.

Create a Virtual Environment
Initialize an isolated Python virtual environment inside your workspace (python -m venv .venv).

Activate the Virtual Environment

Windows (PowerShell): Run .\.venv\Scripts\Activate.ps1

macOS / Linux: Run source .venv/bin/activate

Install the PyVLara Package
Install the framework via pip from PyPI, your GitHub repository, or the local .whl distribution file (pip install pyvlara or pip install pyvlara-0.1.0-py3-none-any.whl).

3. Creating & Running a New Project

Scaffold a New Application
Run pyvlara new my-app to generate a complete Laravel-structured project folder with a pre-configured .env file and security key.

Enter the Project Directory
Navigate into your new application folder (cd my-app).

Run Database Migrations
Execute python artisan migrate to initialize the SQLite database and create the default tables.

Start the Development Server
Run python artisan serve and open http://127.0.0.1:8000 in your browser. The server automatically reloads whenever you save changes to your Python, HTML, or .env files.

4. Daily Development Workflow

Configure Environment Settings: Update application name, debug mode, and database settings in .env and config/*.py.

Token Authentication: Applications with a token guard must have an `APP_KEY` containing at least 32 bytes of key material. New applications generate this key during installation; for an existing app use `python artisan key:generate`. Startup fails if a configured token guard has a missing, blank, malformed, or weak key. Keep the same key across replicas; rotating it invalidates existing tokens. Session-only applications with no token guard do not require `APP_KEY` for authentication.

Cache: Select the default store with CACHE_STORE=array, file, or database. Use `from pyvlara.Support.Facades.Cache import Cache`, then `Cache.put("report:42", result, ttl=300)` or `Cache.remember("report:42", 300, build_report)`. Values must be JSON-serializable. TTL values are seconds; omit TTL to keep a value until it is forgotten or the store is cleared. The array store is process-local, while the file store persists across restarts.

Database Cache: Set CACHE_STORE=database and run python artisan migrate to create the cache_entries table.

Clear Cache: Run python artisan cache:clear to clear entries from the configured default cache store.

Sessions: Set `SESSION_DRIVER=file` or `SESSION_DRIVER=database` and configure `SESSION_LIFETIME=120` in minutes (the default). Optionally set `SESSION_TABLE=sessions` to change the database table name. Session lifetime is an idle timeout renewed on each request, and the browser cookie uses the same lifetime. The cookie name is `pyvlara_session`. Database sessions use the `sessions` table created by `python artisan migrate`. Run `python artisan session:prune` periodically to remove expired sessions from the configured backend.

Generate Models, Migrations & Controllers: Run python artisan make:model Post -mcr to create a model, database migration, and RESTful resource controller in one step.

Create Individual Components:

Controllers: python artisan make:controller PostController --resource

Migrations: python artisan make:migration create_posts_table

Form Validators: python artisan make:request StorePostRequest

Middleware: python artisan make:middleware CheckRole

Define Routes: Register web endpoints in routes/web.py and API endpoints (automatically prefixed with /api) in routes/api.py.

Inspect Registered Routes: Run python artisan route:list to view all active URIs, HTTP methods, route names, and controller mappings.

Build Views: Place HTML templates inside resources/views/ and render them from controllers using dot notation (e.g., posts.index).

Monitor Application Logs: Check storage/logs/pyvlara.log for recorded application events and error tracebacks.

pip install "pyvlara @ git+https://github.com/virendrakumarmishra/pyvlara-framework.git"

Installation:

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install "pyvlara @ git+https://github.com/virendrakumarmishra/pyvlara-framework.git"

pyvlara --help
pyvlara new my-app