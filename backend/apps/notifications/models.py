from django.db import models

from core.mixins import CompanyScoped


class Notification(CompanyScoped):
    """
    Created exclusively by tasks/deadline_scanner.py (Step 19) — never
    through the API. Both notification types reference `lease` (a
    ComplianceDocument always belongs to a lease, so this stays a single
    consistent join column for both categories); `compliance_document` is
    only set for the second type.
    """

    class NotificationType(models.TextChoices):
        LEASE_EXPIRY = "lease_expiry", "Lease Expiry"
        COMPLIANCE_DOCUMENT_EXPIRY = "compliance_document_expiry", "Compliance Document Expiry"

    notification_type = models.CharField(max_length=30, choices=NotificationType.choices)
    lease = models.ForeignKey("leases.Lease", on_delete=models.CASCADE, related_name="notifications")
    compliance_document = models.ForeignKey(
        "compliance.ComplianceDocument",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    expiry_cycle_date = models.DateField(
        help_text=(
            "The specific expiry date this notification is about — "
            "lease.end_date or compliance_document.expiry_date at the "
            "time the scan ran. Part of the idempotency key below: if "
            "the underlying date is later changed (e.g. a lease is "
            "renewed), a fresh notification is correctly generated for "
            "the new date rather than being silently treated as a dupe."
        )
    )
    message = models.CharField(max_length=500)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        base_manager_name = "all_objects"
        constraints = [
            # The spec describes the idempotency key as a single unique
            # constraint on (lease_id, notification_type,
            # expiry_cycle_date). Implemented literally, that would be
            # wrong in two ways: (1) two DIFFERENT compliance documents
            # on the SAME lease, expiring in the same window, would
            # collide on that tuple and only one notification would ever
            # be created — silently losing the other document's alert;
            # (2) PostgreSQL treats NULL as distinct from every other
            # NULL in a unique index, so if compliance_document were
            # simply included as a nullable column in one shared
            # constraint, two lease_expiry notifications for the SAME
            # lease and cycle date (both with compliance_document=NULL)
            # would NOT actually collide — breaking the exact idempotency
            # the constraint exists to guarantee. Splitting into two
            # conditional (partial) unique indexes — one scoped to each
            # notification_type via `condition=` — fixes both problems:
            # each category gets its own, fully correct uniqueness rule.
            models.UniqueConstraint(
                fields=["lease", "notification_type", "expiry_cycle_date"],
                condition=models.Q(notification_type="lease_expiry"),
                name="unique_lease_expiry_notification_per_cycle",
            ),
            models.UniqueConstraint(
                fields=["compliance_document", "notification_type", "expiry_cycle_date"],
                condition=models.Q(notification_type="compliance_document_expiry"),
                name="unique_compliance_document_notification_per_cycle",
            ),
        ]

    def __str__(self):
        return self.message
