import os

from .base import *  # noqa: F401,F403

DEBUG = False

# No fallback default here on purpose — a production deploy with an unset
# ALLOWED_HOSTS should fail loudly at startup, not silently accept any Host header.
ALLOWED_HOSTS = os.environ["DJANGO_ALLOWED_HOSTS"].split(",")

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 7  # 1 week
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# WhiteNoise serves the Django admin's static files (CSS/JS) directly from
# the app process — no separate nginx/CDN needed for a project this size.
# Inserted right after SecurityMiddleware per WhiteNoise's own placement docs.
MIDDLEWARE = MIDDLEWARE[:1] + ["whitenoise.middleware.WhiteNoiseMiddleware"] + MIDDLEWARE[1:]

STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
