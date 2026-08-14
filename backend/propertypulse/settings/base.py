import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

# This file lives at backend/propertypulse/settings/base.py, so three
# .parent calls walks back up to backend/ — the directory manage.py,
# media/, and .env all live in.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Populates os.environ from backend/.env when running manage.py directly
# on the host. Inside Docker this is a no-op: docker-compose.yml's
# `env_file: ./backend/.env` already injects these variables before the
# Python process even starts.
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "corsheaders",
    "django_filters",
    "simple_history",
    # Local apps — domain-organised, see apps/ directory
    "apps.accounts",
    "apps.properties",
    "apps.tenants",
    "apps.leases",
    "apps.compliance",
    "apps.maintenance",
    "apps.notifications",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
    "core.middleware.CurrentCompanyMiddleware",
]

ROOT_URLCONF = "propertypulse.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        # Required so Django admin's own templates (login page, change
        # forms, etc.) are found without us having to copy them in.
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "propertypulse.wsgi.application"
ASGI_APPLICATION = "propertypulse.asgi.application"

# Custom user model with a company FK — see apps/accounts/models.py.
# Must be set before the first migration ever runs.
AUTH_USER_MODEL = "accounts.User"

DATABASES = {
    "default": dj_database_url.parse(os.environ["DATABASE_URL"], conn_max_age=600)
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Django's default hasher order already leads with PBKDF2 — listed here
# explicitly so the choice is visible instead of implicit. PBKDF2 (Django's
# PBKDF2PasswordHasher, ~260k SHA256 iterations as of Django 5.1) needs no
# extra dependency and is still considered secure at a high iteration count.
# To upgrade to Argon2 (winner of the 2015 Password Hashing Competition,
# more resistant to GPU/ASIC cracking): add `argon2-cffi` to requirements.txt
# and put "django.contrib.auth.hashers.Argon2PasswordHasher" first below.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# --- Django REST Framework ---
REST_FRAMEWORK = {
    # JWT only. The API is a stateless SPA backend with no server-rendered
    # login form, so there's no CSRF token to pair with session auth here.
    # The Django admin's session authentication is configured entirely
    # separately (it's plain Django, not DRF) and never touches this list.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
}

# --- JWT (djangorestframework-simplejwt) ---
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "SIGNING_KEY": os.environ["JWT_SIGNING_KEY"],
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# --- CORS (React dev server origin) ---
CORS_ALLOWED_ORIGINS = [
    origin for origin in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",") if origin
]

# --- Redis cache: dashboard upcoming-deadlines summary ---
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.environ["REDIS_URL"],
        "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
    }
}

# --- Celery ---
CELERY_BROKER_URL = os.environ["CELERY_BROKER_URL"]
CELERY_RESULT_BACKEND = os.environ["CELERY_RESULT_BACKEND"]
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
# Explicit rather than left to Celery's default: Celery 5.x warns on
# every worker/beat startup that this will become mandatory in 6.0.
# Setting it now means the worker keeps retrying its connection to Redis
# if that container isn't ready yet on first boot (relevant here — Redis,
# the backend, and Celery all start roughly together in docker-compose.yml)
# instead of the worker giving up after one failed attempt.
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# --- MongoDB: compliance-document metadata, read directly by core/mongo_client.py ---
MONGO_URI = os.environ["MONGO_URI"]
MONGO_DB_NAME = os.environ["MONGO_DB_NAME"]

# --- PropertyPulse-specific settings ---
COMPLIANCE_DEADLINE_DAYS = int(os.environ.get("COMPLIANCE_DEADLINE_DAYS", 30))
MAX_UPLOAD_SIZE_MB = int(os.environ.get("MAX_UPLOAD_SIZE_MB", 10))
ALLOWED_UPLOAD_CONTENT_TYPES = ["application/pdf", "image/jpeg", "image/png"]

# When Celery Beat triggers tasks/deadline_scanner.py's daily scan.
# Read by tasks/celery.py's beat_schedule — kept here rather than a bare
# os.environ read in celery.py so every configurable knob in the project
# flows through Django settings the same way, one source of truth.
DEADLINE_SCAN_HOUR = int(os.environ.get("DEADLINE_SCAN_HOUR", 8))
DEADLINE_SCAN_MINUTE = int(os.environ.get("DEADLINE_SCAN_MINUTE", 0))

# --- Security — deliberately NOT disabled, see README ---
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
