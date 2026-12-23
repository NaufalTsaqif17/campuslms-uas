import os
import sys
import threading
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CODE_DIR = ROOT_DIR / 'code'
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'simplelms.settings')

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()

_bootstrap_lock = threading.Lock()
_bootstrapped = False


def _ensure_database_ready() -> None:
    """Jalankan migrate & seed_campus sekali saja saat database cloud (Neon) masih kosong."""
    global _bootstrapped
    if _bootstrapped:
        return
    with _bootstrap_lock:
        if _bootstrapped:
            return
        from django.core.management import call_command
        from django.db import OperationalError, ProgrammingError
        from core.models import CampusBuilding

        try:
            has_data = CampusBuilding.objects.exists()
        except (OperationalError, ProgrammingError):
            call_command('migrate', '--noinput', verbosity=0)
            has_data = False

        if not has_data:
            call_command('seed_campus', verbosity=0)

        _bootstrapped = True


def app(environ, start_response):
    _ensure_database_ready()
    return application(environ, start_response)
