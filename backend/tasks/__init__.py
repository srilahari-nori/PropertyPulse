from .celery import app as celery_app

# Standard Django+Celery boilerplate (from Celery's own docs): importing
# the app here, and exposing it as `celery_app`, ensures the app is
# loaded whenever anything imports the `tasks` package — including
# Django's own startup — so `@celery_app.task`-decorated functions always
# have an app to register themselves against.
__all__ = ("celery_app",)
