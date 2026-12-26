::: {align="center"}
# PyVLara

### A Laravel-inspired web framework for Python

Build structured Python web applications with familiar MVC concepts and
tools for routing, database access, authentication, caching, queues, and
more.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-0.1.0-blue)](https://github.com/virendrakumarmishra/pyvlara-framework)
[![License](https://img.shields.io/badge/license-MIT-green)](https://github.com/virendrakumarmishra/pyvlara-framework)

[Developer
Documentation](./PyVLara_Complete_Developer_Documentation_v_0.1.0.docx)
· [GitHub
Repository](https://github.com/virendrakumarmishra/pyvlara-framework) ·
[Report an
Issue](https://github.com/virendrakumarmishra/pyvlara-framework/issues)
:::

------------------------------------------------------------------------

## What is PyVLara?

PyVLara is a Python web framework inspired by Laravel's structured
development workflow. It helps developers organise web applications
using routes, controllers, models, views, configuration, and
command-line tools.

PyVLara is under active development. Developers are welcome to try it,
report issues, suggest improvements, and contribute.

## Features

The repository includes components for:

-   **Application structure:** project scaffolding, application
    bootstrap, configuration and environment settings.
-   **Routing and HTTP:** web and API routes, request/response handling
    and middleware.
-   **Controllers and views:** controller generation and Jinja-based
    templates.
-   **Database:** SQLite, optional MySQL and PostgreSQL drivers, query
    builder, models, relationships, schema tools and migrations.
-   **Authentication:** session and token guards, password hashing and
    access-control components.
-   **Sessions and CSRF:** session handling and request protection.
-   **Caching:** array, file and database cache stores.
-   **Queues and events:** queue components, event dispatching and
    queued listeners.
-   **Mail and filesystem:** mail components and local storage
    management.
-   **Console and scheduling:** `pyvlara` project commands, `artisan`
    commands and scheduled task components.
-   **Concurrency:** synchronous, thread and process execution drivers.
-   **Validation and exceptions:** request validation and application
    exception handling.

Component availability does not mean every production use case has been
fully tested. Check the developer documentation and test the features
your application needs.

## Requirements

-   Python 3.10 or newer
-   pip
-   Windows, macOS or Linux

## Installation

### 1. Create a virtual environment

**Windows PowerShell**

``` powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

``` bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install PyVLara

Install the package:

``` bash
pip install pyvlara
```

Or install the current source from GitHub:

``` bash
pip install "pyvlara @ git+https://github.com/virendrakumarmishra/pyvlara-framework.git"
```

### 3. Check the CLI

``` bash
pyvlara --help
```

## Create your first project

Create a new application:

``` bash
pyvlara new my-app
```

Enter the project directory:

``` bash
cd my-app
```

Run database migrations:

``` bash
python artisan migrate
```

Start the development server:

``` bash
python artisan serve
```

Open <http://127.0.0.1:8000> in your browser.

The project generator creates the application structure and initial
configuration. Review the generated `.env` and `config` files before
using the application.

## Common Artisan commands

Run these commands from inside your generated project.

  ------------------------------------------------------------------------------------------------
  Command                                                      Purpose
  ------------------------------------------------------------ -----------------------------------
  `python artisan`                                             Display available application
                                                               commands

  `python artisan serve`                                       Start the development server

  `python artisan migrate`                                     Run pending database migrations

  `python artisan route:list`                                  Display registered routes

  `python artisan make:model Post -mcr`                        Generate a model, migration and
                                                               resource controller

  `python artisan make:controller PostController --resource`   Generate a resource controller

  `python artisan make:migration create_posts_table`           Generate a migration

  `python artisan make:request StorePostRequest`               Generate a form request class

  `python artisan make:middleware CheckRole`                   Generate middleware

  `python artisan key:generate`                                Generate an application key

  `python artisan cache:clear`                                 Clear the configured cache store

  `python artisan session:prune`                               Remove expired sessions
  ------------------------------------------------------------------------------------------------

To see the commands and options available in your installed version:

``` bash
python artisan --help
```

## Application structure

A generated application follows a Laravel-inspired layout. The exact
files may vary by version.

``` text
my-app/
├── app/
│   ├── Http/
│   │   ├── Controllers/
│   │   ├── Middleware/
│   │   └── Requests/
│   └── Models/
├── bootstrap/
├── config/
├── database/
│   ├── migrations/
│   └── seeders/
├── resources/
│   └── views/
├── routes/
│   ├── api.py
│   └── web.py
├── storage/
│   └── logs/
├── .env
└── artisan
```

## Routes

Register browser routes in `routes/web.py` and API routes in
`routes/api.py`. API routes are automatically prefixed with `/api`.

Use the route list command to inspect registered routes:

``` bash
python artisan route:list
```

Refer to the developer documentation for the exact route registration
methods and controller syntax for this version.

## Database drivers

SQLite support is included. MySQL and PostgreSQL drivers are optional
dependencies.

**MySQL**

``` bash
pip install "pyvlara[mysql]"
```

**PostgreSQL**

``` bash
pip install "pyvlara[pgsql]"
```

**Both optional drivers**

``` bash
pip install "pyvlara[all-db]"
```

Configure your connection in the application's `.env` and database
configuration files. Keep database credentials out of source control.

Then run:

``` bash
python artisan migrate
```

## Environment and security

-   Keep `.env` out of Git and never publish secrets.
-   Applications using a token guard require a strong `APP_KEY` with at
    least 32 bytes of key material.
-   Newly generated applications create an application key. For an
    existing application, use `python artisan key:generate` when needed.
-   Keep the same key across application instances that share
    authentication state.
-   Use debug mode only during local development.
-   Configure session and cache drivers for your deployment environment.
-   Review authentication, session, CSRF and database settings before
    making an application publicly accessible.

Changing the application key can invalidate existing tokens.

## Developer documentation

The repository includes the **PyVLara Complete Developer Documentation
v0.1.0**:

[Read the DOCX developer
documentation](./PyVLara_Complete_Developer_Documentation_v_0.1.0.docx)

It covers installation, configuration, framework components, APIs,
methods and usage examples. Since the framework is evolving, use the
guide together with the source code.

## Contributing

Contributions are welcome. You can help by:

-   Reporting reproducible bugs.
-   Suggesting features and improvements.
-   Improving documentation and examples.
-   Adding tests.
-   Fixing issues and submitting pull requests.

### How to contribute

1.  Fork this repository.
2.  Create a branch for your change.
3.  Make a focused change and add or update tests where appropriate.
4.  Run the relevant checks locally.
5.  Submit a pull request with a clear description.

For a large change, open an issue first so the approach can be
discussed.

-   **Issues:**
    https://github.com/virendrakumarmishra/pyvlara-framework/issues
-   **Pull requests:**
    https://github.com/virendrakumarmishra/pyvlara-framework/pulls

## Reporting a bug

Please include:

-   PyVLara version and Python version.
-   Operating system.
-   The command or code that caused the problem.
-   Expected and actual results.
-   Full traceback or relevant log output.
-   A small reproduction example, with secrets removed.

Never include passwords, API keys, access tokens or production data in
an issue.

## Project status

PyVLara is currently at the early `0.1.0` stage and is actively being
developed. APIs and behaviour may change between releases. Evaluate it
in a development or test environment before relying on it for production
workloads.

## License

The package metadata declares the MIT License. Refer to the repository
for the current licensing terms.

------------------------------------------------------------------------

::: {align="center"}
**Built by [Virendra Kumar
Mishra](https://github.com/virendrakumarmishra)**

Try PyVLara, share your feedback, and help improve it.

[Star the
repository](https://github.com/virendrakumarmishra/pyvlara-framework)
:::
