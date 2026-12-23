from django.test.runner import DiscoverRunner
from .settings import *  # noqa: F401,F403


class SingleProcessTestRunner(DiscoverRunner):
    def __init__(self, *args, **kwargs):
        kwargs['parallel'] = 1
        super().__init__(*args, **kwargs)


TEST_RUNNER = 'simplelms.test_settings.SingleProcessTestRunner'

DATABASES = {'default': {
    'ENGINE': 'django.db.backends.sqlite3',
    'NAME': ':memory:',
}}

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]
