from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Superuser-only back-office — see core/middleware.py's
    # CurrentCompanyMiddleware for how it gets an unscoped view across
    # every company, and each app's admin.py (Steps 11-16) for the actual
    # customisation (list filters, search, inlines) on each model.
    path("admin/", admin.site.urls),
    # Every domain app's DRF router, mounted under its own /api/<app>/
    # prefix. Each app's urls.py (Steps 11-17) already builds its own
    # router.urls internally — this file only decides where each one is
    # mounted, keeping that decision in a single place rather than
    # scattered across app configs.
    path("api/accounts/", include("apps.accounts.urls")),
    path("api/properties/", include("apps.properties.urls")),
    path("api/tenants/", include("apps.tenants.urls")),
    path("api/leases/", include("apps.leases.urls")),
    path("api/compliance/", include("apps.compliance.urls")),
    path("api/maintenance/", include("apps.maintenance.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
]

if settings.DEBUG:
    # Serves uploaded lease PDFs / compliance certificates (MEDIA_ROOT) in
    # local development. Django's runserver doesn't serve MEDIA_URL on its
    # own — django.contrib.staticfiles' DEBUG-mode auto-serving only
    # covers STATIC_URL (the admin's own CSS/JS), not user-uploaded media
    # — so this has to be wired up explicitly. Never active when
    # DEBUG=False (settings/prod.py): a real deployment would serve media
    # through a dedicated web server or object storage rather than through
    # the Django process itself, which is outside this project's
    # zero-cost, fully-local-Docker scope.
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
