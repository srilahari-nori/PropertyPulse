import logging
import time
from collections import defaultdict
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.compliance.models import ComplianceDocument
from apps.leases.models import Lease
from apps.notifications.models import Notification
from core.managers import clear_current_company, set_bypass_company_scoping

from .celery import app

logger = logging.getLogger(__name__)


@app.task
def scan_for_expiring_deadlines():
    """
    Triggered daily by Celery Beat (tasks/celery.py's beat_schedule).
    Runs entirely outside the request-response cycle — a synchronous scan
    over every lease and compliance document on every dashboard page load
    would make the page get slower in direct proportion to how much data
    PropertyPulse is tracking. Running it here, on a schedule, is what
    keeps a page load a constant-time Redis read regardless of scale —
    see apps/notifications/views.py's DashboardSummaryView, which this
    task is the sole writer for.

    Steps, in order: (1) find leases expiring within
    settings.COMPLIANCE_DEADLINE_DAYS, (2) find compliance documents
    expiring in the same window, (3) create a Notification for each,
    idempotently, (4) refresh the per-company dashboard cache, (5) log
    how many notifications were created and how long the scan took.
    """
    start_time = time.monotonic()

    # This task must see every company's leases/documents to scan all of
    # them in one pass — the opposite of everywhere else in the codebase,
    # which deliberately fails closed to "no data" without an explicit
    # company. bypass mode is core/managers.py's documented escape hatch
    # for exactly this case. Cleared in `finally` because Celery worker
    # processes are reused across tasks — leaving bypass mode set here
    # would let the NEXT unrelated task run unscoped too.
    set_bypass_company_scoping()
    try:
        notifications_created = _scan_leases() + _scan_compliance_documents()
        _refresh_dashboard_caches()
    finally:
        clear_current_company()

    elapsed_seconds = time.monotonic() - start_time
    logger.info(
        "Deadline scan complete: %s notification(s) created in %.2fs.",
        notifications_created,
        elapsed_seconds,
    )
    return {"notifications_created": notifications_created, "elapsed_seconds": elapsed_seconds}


def _scan_leases():
    """
    Finds every ACTIVE lease expiring within the configured window
    (including already-overdue ones still marked active — a lease no one
    updated past its own end date is exactly the kind of thing this
    feature exists to surface, not something to quietly skip) and
    ensures a LEASE_EXPIRY notification exists for each.
    """
    cutoff = timezone.localdate() + timedelta(days=settings.COMPLIANCE_DEADLINE_DAYS)
    expiring_leases = Lease.objects.filter(
        status=Lease.Status.ACTIVE, end_date__lte=cutoff
    ).select_related("company", "tenant", "unit")

    created_count = 0
    for lease in expiring_leases:
        # get_or_create's lookup kwargs deliberately match the columns
        # covered by Notification's unique_lease_expiry_notification_per_
        # cycle constraint (apps/notifications/models.py). That DB-level
        # constraint is what makes this genuinely race-safe, not just
        # "usually fine": Django's get_or_create wraps the create() in a
        # transaction and, if two scan runs somehow overlap and both try
        # to insert the same row, catches the resulting IntegrityError
        # and retries the get() — so the uniqueness guarantee comes from
        # PostgreSQL itself, not from this Python code being single-
        # threaded. Running this task twice (e.g. after a retry) creates
        # zero duplicate notifications.
        _, created = Notification.objects.get_or_create(
            lease=lease,
            notification_type=Notification.NotificationType.LEASE_EXPIRY,
            expiry_cycle_date=lease.end_date,
            defaults={
                "company": lease.company,
                "message": (
                    f"Lease for {lease.tenant.full_name} at {lease.unit} "
                    f"expires on {lease.end_date:%Y-%m-%d}."
                ),
            },
        )
        if created:
            created_count += 1

    return created_count


def _scan_compliance_documents():
    """
    Mirrors _scan_leases() for the compliance-document side. Reads only
    ComplianceDocument.expiry_date (the Postgres-normalized field from
    apps/compliance/models.py) — never queries MongoDB during the scan,
    which is the entire point of mirroring that one date into Postgres in
    the first place.
    """
    cutoff = timezone.localdate() + timedelta(days=settings.COMPLIANCE_DEADLINE_DAYS)
    expiring_documents = ComplianceDocument.objects.filter(
        expiry_date__isnull=False, expiry_date__lte=cutoff
    ).select_related("company", "lease", "lease__tenant")

    created_count = 0
    for document in expiring_documents:
        _, created = Notification.objects.get_or_create(
            compliance_document=document,
            notification_type=Notification.NotificationType.COMPLIANCE_DOCUMENT_EXPIRY,
            expiry_cycle_date=document.expiry_date,
            defaults={
                "company": document.company,
                "lease": document.lease,
                "message": (
                    f"{document.get_document_type_display()} for "
                    f"{document.lease.tenant.full_name} expires on "
                    f"{document.expiry_date:%Y-%m-%d}."
                ),
            },
        )
        if created:
            created_count += 1

    return created_count


def _refresh_dashboard_caches():
    """
    Rebuilds the dashboard:deadlines:{company_id} Redis key for every
    company that currently has an upcoming lease or document deadline —
    the sole writer for the cache apps/notifications/views.py's
    DashboardSummaryView reads. Grouped by company in Python from two
    bulk queries, rather than looping over companies and querying once
    per company, so this stays a small constant number of Postgres
    queries no matter how many companies exist.
    """
    cutoff = timezone.localdate() + timedelta(days=settings.COMPLIANCE_DEADLINE_DAYS)

    leases_by_company = defaultdict(list)
    leases = Lease.objects.filter(status=Lease.Status.ACTIVE, end_date__lte=cutoff).select_related(
        "tenant", "unit"
    )
    for lease in leases:
        leases_by_company[lease.company_id].append(
            {
                "lease_id": lease.id,
                "tenant": lease.tenant.full_name,
                "unit": str(lease.unit),
                "end_date": lease.end_date.isoformat(),
            }
        )

    documents_by_company = defaultdict(list)
    documents = ComplianceDocument.objects.filter(
        expiry_date__isnull=False, expiry_date__lte=cutoff
    ).select_related("lease__tenant")
    for document in documents:
        documents_by_company[document.company_id].append(
            {
                "document_id": document.id,
                "document_type": document.document_type,
                "tenant": document.lease.tenant.full_name,
                "expiry_date": document.expiry_date.isoformat(),
            }
        )

    company_ids = set(leases_by_company) | set(documents_by_company)
    generated_at = timezone.now().isoformat()

    for company_id in company_ids:
        summary = {
            "expiring_leases": leases_by_company.get(company_id, []),
            "expiring_documents": documents_by_company.get(company_id, []),
            "generated_at": generated_at,
        }
        # No timeout: this key is refreshed only by this scan (once
        # daily), so it should persist until the NEXT scan overwrites it
        # rather than silently expiring in between and falling back to
        # DashboardSummaryView's empty placeholder for the rest of the day.
        cache.set(f"dashboard:deadlines:{company_id}", summary, timeout=None)
