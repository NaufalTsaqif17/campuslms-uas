import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CODE_DIR = ROOT_DIR / 'code'
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'simplelms.settings')

from simplelms.wsgi import app, application  # noqa: E402,F401
