import os

from django.core.wsgi import get_wsgi_application

# Mirrors manage.py's own default — this is the entry point gunicorn
# (settings/prod.py's production server, requirements.txt) imports
# directly in production, bypassing manage.py entirely, so it needs its
# own DJANGO_SETTINGS_MODULE fallback.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "propertypulse.settings.dev")

application = get_wsgi_application()
