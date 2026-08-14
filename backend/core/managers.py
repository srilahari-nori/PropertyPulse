import threading

from django.db import models

# One instance per OS thread. Django's dev server and most production WSGI
# servers (gunicorn sync workers) handle one request per thread/process at a
# time, so "the current thread" is a safe stand-in for "the current request".
# Celery workers are also single-threaded per task by default, so the same
# storage works there too — see set_current_company()'s Celery usage note below.
_thread_locals = threading.local()


def set_current_company(company):
    """
    Called once per request/task, as early as possible, by whichever layer
    identified the authenticated user's company:
      - core/middleware.py, for superuser/admin session requests
      - core/mixins.py's CompanyScopedViewMixin, for JWT API requests
      - tasks/deadline_scanner.py, explicitly, before querying each company
        in turn (Celery has no "request" to attach a company to)
    """
    _thread_locals.company = company
    _thread_locals.bypass = False


def set_bypass_company_scoping():
    """
    Switches TenantAwareManager to return every row, unfiltered.
    Used for: superusers in the Django admin (who must see all companies),
    and Celery tasks that need to scan across every company before
    processing each one individually.
    """
    _thread_locals.company = None
    _thread_locals.bypass = True


def clear_current_company():
    """
    Resets thread-local state to a safe default. MUST be called at the end
    of every request/task that called set_current_company() or
    set_bypass_company_scoping() — otherwise, on a threaded server that
    reuses worker threads, one user's company could silently leak into the
    next unrelated request handled by the same thread.
    """
    _thread_locals.company = None
    _thread_locals.bypass = False


def get_current_company():
    return getattr(_thread_locals, "company", None)


def is_scoping_bypassed():
    return getattr(_thread_locals, "bypass", False)


class TenantAwareManager(models.Manager):
    """
    Default manager for every CompanyScoped model (see core/mixins.py).
    Overrides get_queryset() so EVERY query made through this manager —
    Model.objects.all(), .filter(), .get(), admin list views, DRF viewsets,
    Celery tasks — is automatically scoped to the current company, with no
    per-view or per-call filter(company=...) required.

    This is what makes the isolation "enforced at the queryset level":
    a developer would have to deliberately bypass this manager (there's no
    way to do it by accident) to see another company's data.
    """

    def get_queryset(self):
        queryset = super().get_queryset()

        if is_scoping_bypassed():
            return queryset

        company = get_current_company()
        if company is None:
            # No company in scope and not explicitly bypassed — this is
            # either an anonymous request or a bug in request setup.
            # Fail closed: return nothing rather than leaking every
            # company's data by accident.
            return queryset.none()

        return queryset.filter(company=company)
