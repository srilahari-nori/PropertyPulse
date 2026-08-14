#!/usr/bin/env python
import os
import sys


def main():
    # dev, not prod — matches docker-compose.yml's DJANGO_SETTINGS_MODULE
    # for every service. A real deployment would set that environment
    # variable to propertypulse.settings.prod explicitly rather than
    # relying on this default.
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "propertypulse.settings.dev")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
