import logging

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class ComplianceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.compliance"
    label = "compliance"

    def ready(self):
        # Runs once, when Django finishes loading the app registry — the
        # first and only place ensure_indexes() (core/mongo_client.py) is
        # actually called from. Imported inside ready() rather than at
        # module level, since importing here runs after settings are
        # fully configured, which get_mongo_db() depends on.
        from core.mongo_client import ensure_indexes

        try:
            ensure_indexes()
        except Exception:
            # ready() runs for EVERY manage.py command — migrate, test,
            # even `manage.py check` — not just when serving requests.
            # MongoDB might not be reachable yet in some of those contexts
            # (e.g. a CI step that runs Django commands before the mongo
            # container is healthy), and that must never prevent Django
            # itself from starting up. Logged, not raised.
            logger.warning("Could not ensure MongoDB indexes at startup.", exc_info=True)
