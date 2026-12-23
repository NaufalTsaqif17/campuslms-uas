import os
import threading

import django
from django.core.handlers.wsgi import WSGIHandler

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'simplelms.settings')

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


class CampusWSGIHandler(WSGIHandler):
    def __call__(self, environ, start_response):
        if os.environ.get('VERCEL') or os.environ.get('AUTO_MIGRATE') == '1':
            _ensure_database_ready()
        return super().__call__(environ, start_response)


django.setup(set_prefix=False)
application = CampusWSGIHandler()
app = application
