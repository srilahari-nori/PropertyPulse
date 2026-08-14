from django.db import models

from core.mixins import CompanyScoped
from core.validators import build_upload_path, validate_upload_file


def compliance_document_upload_path(instance, filename):
    return build_upload_path(instance, filename, "compliance_documents")


class ComplianceDocument(CompanyScoped):
    """
    The Postgres side of a compliance document. Holds everything that's
    genuinely the same shape across every document type — the uploaded
    file itself, which lease it belongs to, and a normalized expiry date
    — while the fields that genuinely differ per type (inspector_name and
    certificate_number for a fire safety cert; policy_number and
    coverage_amount for an insurance policy) live in MongoDB instead. See
    mongo_models.py for why, and the README for the full MongoDB-vs-JSONB
    justification.
    """

    class DocumentType(models.TextChoices):
        FIRE_SAFETY_CERTIFICATE = "fire_safety_certificate", "Fire Safety Certificate"
        INSURANCE_POLICY = "insurance_policy", "Insurance Policy"
        INSPECTION_REPORT = "inspection_report", "Inspection Report"

    lease = models.ForeignKey(
        "leases.Lease", on_delete=models.CASCADE, related_name="compliance_documents"
    )
    document_type = models.CharField(max_length=30, choices=DocumentType.choices)
    file = models.FileField(upload_to=compliance_document_upload_path, validators=[validate_upload_file])
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    file_size = models.PositiveIntegerField(help_text="Size in bytes.")

    # A normalized copy of whichever field MongoDB's per-type schema uses
    # as ITS expiry date (next_inspection_due / policy_end / follow_up_due
    # — see mongo_models.py's `expiry_field` on each dataclass). Duplicated
    # here on purpose: it's what lets tasks/deadline_scanner.py find every
    # expiring compliance document with one fast Postgres date-range
    # query, instead of querying MongoDB — with a different field name
    # per document type — during a scan that needs to stay fast. Kept in
    # sync by ComplianceDocumentSerializer.create() whenever the MongoDB
    # side is written.
    expiry_date = models.DateField(null=True, blank=True)

    # The _id (as a string) of this document's variable-schema metadata
    # in MongoDB's compliance_documents collection. Postgres has no
    # foreign-key mechanism into a different database engine, so this is
    # just plain text — the join between the two databases happens in
    # application code (see serializers.py's get_metadata()), not at the
    # database layer.
    mongo_document_id = models.CharField(max_length=24, unique=True)

    class Meta:
        ordering = ["-created_at"]
        base_manager_name = "all_objects"

    def __str__(self):
        return f"{self.get_document_type_display()} — {self.original_filename}"
