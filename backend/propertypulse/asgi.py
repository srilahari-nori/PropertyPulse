import os

from django.core.asgi import get_asgi_application

# Not actively used by this project (Django runs sync throughout — see
# the README's async-processing section on why Celery, not ASGI, is the
# concurrency answer here), but ASGI_APPLICATION is set in settings/base.py
# and Django's own tooling expects this module to exist and be importable
# regardless of whether an ASGI server is actually deployed.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "propertypulse.settings.dev")

application = get_asgi_application()
