import importlib.util
import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv_file(env_path: Path) -> None:
    """Muat variabel lingkungan dari file .env lokal jika ada (tanpa ketergantungan eksternal)."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, val = line.split('=', 1)
        key = key.strip()
        val = val.strip().strip("'\"")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv_file(BASE_DIR.parent / '.env')
_load_dotenv_file(BASE_DIR / '.env')

SECRET_KEY = os.environ.get(
    'SECRET_KEY',
    'django-insecure-campuslms-uas-pss-2026-demo-secret-key',
)
DEBUG = os.environ.get('DEBUG', 'True').lower() in ('1', 'true', 'yes')

_default_hosts = [
    'localhost',
    '127.0.0.1',
    'testserver',
    '.vercel.app',
    '.onrender.com',
    '.koyeb.app',
    '.railway.app',
]
_env_hosts = [
    h.strip() for h in os.environ.get('ALLOWED_HOSTS', '').split(',') if h.strip()
]
ALLOWED_HOSTS = list(dict.fromkeys(_default_hosts + _env_hosts))

_default_origins = [
    'http://localhost:8000',
    'http://127.0.0.1:8000',
    'http://localhost:8008',
    'http://127.0.0.1:8008',
    'https://*.vercel.app',
    'https://*.onrender.com',
    'https://*.koyeb.app',
    'https://*.railway.app',
]
_env_origins = [
    o.strip() for o in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()
]
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(_default_origins + _env_origins))

HAS_WHITENOISE = importlib.util.find_spec('whitenoise') is not None
HAS_SILK = (
    importlib.util.find_spec('silk') is not None
    and os.environ.get('ENABLE_SILK', '0').lower() in ('1', 'true', 'yes')
)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'core',
]
if HAS_SILK:
    INSTALLED_APPS.append('silk')

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
]
if HAS_WHITENOISE:
    MIDDLEWARE.append('whitenoise.middleware.WhiteNoiseMiddleware')
if HAS_SILK:
    MIDDLEWARE.append('silk.middleware.SilkyMiddleware')
MIDDLEWARE += [
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'simplelms.urls'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': True,
    'OPTIONS': {
        'context_processors': [
            'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
        ],
    },
}]

WSGI_APPLICATION = 'simplelms.wsgi.application'


def _parse_database_url(url: str) -> dict:
    """Parse PostgreSQL / SQLite DATABASE_URL (kompatibel dengan Neon, Render, Railway)."""
    clean_url = url.strip().strip("'\"")
    if clean_url.lower().startswith('psql '):
        clean_url = clean_url[5:].strip().strip("'\"")
    parsed = urlparse(clean_url)
    scheme = parsed.scheme.lower()
    if scheme.startswith('sqlite'):
        db_path = unquote(parsed.path.lstrip('/')) or str(BASE_DIR / 'db.sqlite3')
        return {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': db_path,
        }
    if scheme in ('postgres', 'postgresql', 'pgsql'):
        query = parse_qs(parsed.query)
        options = {}
        if 'sslmode' in query:
            options['sslmode'] = query['sslmode'][0]
        elif 'neon.tech' in (parsed.hostname or ''):
            options['sslmode'] = 'require'
        cfg = {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': unquote(parsed.path.lstrip('/')),
            'USER': unquote(parsed.username or ''),
            'PASSWORD': unquote(parsed.password or ''),
            'HOST': parsed.hostname or 'localhost',
            'PORT': str(parsed.port or 5432),
            'CONN_MAX_AGE': 0,
            'CONN_HEALTH_CHECKS': True,
        }
        if options:
            cfg['OPTIONS'] = options
        return cfg
    raise ValueError(f'Skema DATABASE_URL tidak didukung: {scheme}')


if os.environ.get('DATABASE_URL'):
    DATABASES = {'default': _parse_database_url(os.environ['DATABASE_URL'])}
elif os.environ.get('DB_HOST'):
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'campus_lms_uas'),
        'USER': os.environ.get('DB_USER', 'simple_user'),
        'PASSWORD': os.environ.get('DB_PASSWORD', 'simple_password'),
        'HOST': os.environ.get('DB_HOST', 'postgres'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }}
else:
    sqlite_path = Path('/tmp/campuslms-uas.sqlite3') if os.environ.get('VERCEL') else (BASE_DIR / 'db.sqlite3')
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': sqlite_path,
    }}

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'campuslms-uas-throttle-cache',
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'id'
TIME_ZONE = 'Asia/Jakarta'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
if HAS_WHITENOISE:
    WHITENOISE_USE_FINDERS = True
    WHITENOISE_AUTOREFRESH = False
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
    }

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_URL = '/login/'

# Pengaturan Keamanan Proxy HTTPS untuk Render / Cloud Hosting
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# Pengaturan Cookie tersendiri
CSRF_COOKIE_NAME = 'campuslms_uas_csrftoken'
SESSION_COOKIE_NAME = 'campuslms_uas_sessionid'
CSRF_FAILURE_VIEW = 'core.views.csrf_failure'

# Konfigurasi JWT & Throttling API (Ruang Lingkup Proyek 3 Mandiri)
JWT_ACCESS_TTL_SECONDS = int(os.environ.get('JWT_ACCESS_TTL_SECONDS', '3600'))
JWT_REFRESH_TTL_SECONDS = int(os.environ.get('JWT_REFRESH_TTL_SECONDS', str(7 * 86400)))

# Format: scope -> (max_requests, window_seconds)
API_THROTTLE_RATES = {
    'anon': (60, 60),
    'user': (180, 60),
    'auth': (15, 60),
}
API_DEFAULT_PAGE_SIZE = 10
API_MAX_PAGE_SIZE = 100
