import os

from celery import Celery
from celery.schedules import crontab

# Mirrors manage.py's own default (Step 20). The web process gets
# DJANGO_SETTINGS_MODULE from docker-compose.yml's environment block, but
# the celery_worker/celery_beat containers run `celery -A tasks.celery
# worker/beat` directly, not through manage.py — so this file needs its
# own fallback for anyone running Celery outside Docker without that env
# var set.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "propertypulse.settings.dev")

app = Celery("propertypulse")

# Pulls every CELERY_* setting (CELERY_BROKER_URL, CELERY_RESULT_BACKEND,
# CELERY_TASK_SERIALIZER, ...) straight out of Django's settings module —
# one source of truth, instead of a parallel Celery-only config file that
# could quietly drift out of sync with settings/base.py.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Explicitly imports tasks/deadline_scanner.py at worker/beat startup so
# its @app.task-decorated function actually gets registered. Deliberately
# NOT app.autodiscover_tasks() — that helper looks for a tasks.py
# submodule INSIDE each INSTALLED_APPS app (e.g. apps/accounts/tasks.py);
# this project's one scheduled task lives in a project-level tasks/
# package instead (per the folder structure), which autodiscovery
# wouldn't find. This line is also what makes `from tasks.celery import
# app` inside deadline_scanner.py safe rather than circular: Celery
# performs this import during its own startup sequence, well after this
# module has finished executing and `app` already exists — not as a
# nested import happening partway through this file.
app.conf.imports = ("tasks.deadline_scanner",)

from django.conf import settings as django_settings  # noqa: E402  (must follow config_from_object)

app.conf.beat_schedule = {
    "daily-compliance-deadline-scan": {
        "task": "tasks.deadline_scanner.scan_for_expiring_deadlines",
        "schedule": crontab(
            hour=django_settings.DEADLINE_SCAN_HOUR,
            minute=django_settings.DEADLINE_SCAN_MINUTE,
        ),
    },
}
