from django.db import models
from simple_history.models import HistoricalRecords

from apps.properties.models import Unit
from apps.tenants.models import Tenant
from core.mixins import CompanyScoped
from core.validators import build_upload_path, validate_upload_file


def lease_document_upload_path(instance, filename):
    return build_upload_path(instance, filename, "lease_documents")


class Lease(CompanyScoped):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        EXPIRED = "expired", "Expired"
        TERMINATED = "terminated", "Terminated"
        RENEWED = "renewed", "Renewed"  # superseded by a newer Lease row

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="leases")
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="leases")
    start_date = models.DateField()
    end_date = models.DateField()
    monthly_rent = models.DecimalField(max_digits=10, decimal_places=2)
    security_deposit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    # Renewal produces a NEW Lease row pointing back at the one it
    # replaces, rather than mutating end_date on the existing row in
    # place — this self-FK is what makes "historical lease records must
    # be preserved on renewal, never overwritten" concrete. The old row's
    # own start_date/end_date/monthly_rent are never touched again after
    # it's superseded; see LeaseViewSet.renew() in views.py for how a new
    # row gets created and linked here.
    renewed_from = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="renewals"
    )
    notes = models.TextField(blank=True)

    # Field-level audit trail on top of the row-level history above:
    # simple_history additionally records every in-place edit to THIS
    # lease (e.g. a staff member correcting a typo'd rent amount) as a
    # timestamped snapshot in a shadow HistoricalLease table, with who
    # made the change (from simple_history's HistoryRequestMiddleware,
    # wired up in settings/base.py's MIDDLEWARE). The renewed_from chain
    # above and this history table answer two different questions: "what
    # were the terms of each past lease term" (renewed_from) vs. "what
    # corrections were made within one lease's own lifetime" (history).
    history = HistoricalRecords()

    class Meta:
        ordering = ["-start_date"]
        base_manager_name = "all_objects"

    def __str__(self):
        return f"{self.tenant.full_name} — {self.unit} ({self.start_date} to {self.end_date})"


class LeaseDocument(CompanyScoped):
    class Category(models.TextChoices):
        SIGNED_LEASE = "signed_lease", "Signed Lease"
        ADDENDUM = "addendum", "Addendum"
        OTHER = "other", "Other"

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="documents")
    file = models.FileField(upload_to=lease_document_upload_path, validators=[validate_upload_file])
    # Captured from the upload itself at save time (see serializers.py),
    # never trusted as client-supplied fields on their own — a client
    # could otherwise claim any filename/content_type it wants.
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    file_size = models.PositiveIntegerField(help_text="Size in bytes.")
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.SIGNED_LEASE)
    expiry_date = models.DateField(
        null=True,
        blank=True,
        help_text="For fixed-term documents (e.g. an addendum with its own expiry). "
        "The lease's own end_date is what the deadline scanner checks for the lease itself.",
    )

    class Meta:
        ordering = ["-created_at"]
        base_manager_name = "all_objects"

    def __str__(self):
        return self.original_filename
