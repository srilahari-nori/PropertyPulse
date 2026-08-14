import threading

from django.conf import settings
from django.db import models

from core.managers import (
    TenantAwareManager,
    clear_current_company,
    set_bypass_company_scoping,
    set_current_company,
)

# Separate thread-local from core/managers.py's company one — this tracks
# "who is making this request", used only to auto-populate created_by/
# updated_by. Kept in this file since only TimeStampedModel below reads it.
_user_locals = threading.local()


def set_current_user(user):
    _user_locals.user = user


def get_current_user():
    return getattr(_user_locals, "user", None)


def clear_current_user():
    _user_locals.user = None


class TimeStampedModel(models.Model):
    """
    Abstract base for EVERY model in the project — company-scoped or not
    (e.g. the Company model itself isn't company-scoped, but still needs
    an audit trail of who created/touched it).

    created_at/updated_at are maintained by the database layer via Django's
    auto_now_add/auto_now. created_by/updated_by are populated from the
    thread-local "current user" set below, so every save() call gets
    stamped automatically — callers never pass `user=` by hand and can't
    forget to.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        editable=False,
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        editable=False,
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        user = get_current_user()
        if user is not None and getattr(user, "is_authenticated", False):
            if self._state.adding:
                self.created_by = user
            self.updated_by = user
        super().save(*args, **kwargs)


class CompanyScoped(TimeStampedModel):
    """
    Abstract base for every model that holds data belonging to a specific
    property management company: Property, Unit, Tenant, Lease,
    ComplianceDocument, MaintenanceRequest, Notification.

    Inheriting this instead of models.Model gets a model, for free:
      - a `company` FK (the isolation boundary itself)
      - created_at/updated_at/created_by/updated_by, via TimeStampedModel
      - objects = TenantAwareManager() as its DEFAULT manager, so every
        ordinary query through it — admin, API, Celery — is scoped
        automatically. See core/managers.py for how that filtering
        actually happens.

    Every CONCRETE subclass must additionally set
    `Meta.base_manager_name = "all_objects"` (Meta attributes on an
    abstract base are NOT inherited by a subclass's own bare `class
    Meta:` unless it explicitly subclasses the parent's Meta, and every
    model in this project declares its own Meta for ordering/constraints/
    etc.) — see any concrete model, e.g. apps/properties/models.py's
    Property, for why: Django uses a model's _base_manager, not its
    default manager, for a specific, narrow set of internal operations —
    refresh_from_db(), forward FK descriptor access (instance.some_fk),
    and the CASCADE-delete collector. If TenantAwareManager were left as
    the base manager too, all three would silently fail closed to "not
    found" the moment no company is in thread-local scope — which is
    exactly the state test code finds itself in immediately after an API
    call's finalize_response() clears it, and is a real (if narrower) risk
    in production for anything that touches these models without an
    HTTP request or Celery task around it (a one-off shell command, a
    data migration, a signal handler).
    """

    company = models.ForeignKey(
        "accounts.Company",
        on_delete=models.CASCADE,
        related_name="%(class)s_set",
    )

    objects = TenantAwareManager()
    # Deliberately unscoped. NOT meant to be reached for from application
    # code (a view or serializer using Model.all_objects instead of
    # Model.objects would silently defeat tenant isolation) — its two
    # legitimate uses are as each concrete model's base_manager (see
    # above) and for direct ORM assertions in tests/, where bypassing
    # scoping to verify persisted state is exactly what's needed.
    all_objects = models.Manager()

    class Meta:
        abstract = True


class CompanyScopedViewMixin:
    """
    Mixin for every DRF APIView/ViewSet serving CompanyScoped data. Put it
    FIRST in the class bases, e.g.:

        class LeaseViewSet(CompanyScopedViewMixin, viewsets.ModelViewSet):
            ...

    This is what makes multi-tenancy work for the JWT/API surface, which
    core/middleware.py deliberately does NOT handle — see that file's
    docstring. request.user isn't resolved from the JWT until DRF's
    authentication runs, which happens inside initial(), not in Django's
    WSGI-level middleware stack.
    """

    def initial(self, request, *args, **kwargs):
        # Runs DRF authentication + permission checks first. If the
        # request is unauthenticated, this raises before we ever reach the
        # lines below — so an unauthenticated request never sets a
        # thread-local company, and the (fail-closed) manager stays scoped
        # to "nothing" for the remainder of this thread's use.
        super().initial(request, *args, **kwargs)

        user = request.user
        set_current_user(user)

        if user.is_authenticated:
            if user.is_superuser:
                set_bypass_company_scoping()
            else:
                set_current_company(user.company)

    def finalize_response(self, request, response, *args, **kwargs):
        # finalize_response() runs unconditionally at the end of DRF's
        # dispatch(), even if a handler raised — so this is always reached,
        # preventing one request's company from leaking into the next
        # request served by the same worker thread.
        response = super().finalize_response(request, response, *args, **kwargs)
        clear_current_company()
        clear_current_user()
        return response

    def perform_create(self, serializer):
        # Belt-and-braces on top of queryset scoping: every object created
        # through this mixin is stamped with the authenticated user's own
        # company, set here server-side — not read from the request body,
        # so a client can't spoof `company` to write into another tenant.
        company = getattr(self.request.user, "company", None)
        if company is not None:
            serializer.save(company=company)
        else:
            serializer.save()
