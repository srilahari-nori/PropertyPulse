import os

from .base import *  # noqa: F401,F403

DEBUG = True

ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

# Plain HTTP is fine in local dev — these would block the DRF browsable API
# and admin login if HTTPS-only cookie flags were turned on without TLS.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
