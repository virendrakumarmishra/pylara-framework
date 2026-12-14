import sys
from pathlib import Path

BASE_PATH = Path(__file__).resolve().parent.parent
if str(BASE_PATH) not in sys.path:
    sys.path.insert(0, str(BASE_PATH))

from bootstrap.app import app  # noqa: E402

# WSGI entry point for Gunicorn / Waitress / uWSGI
application = app