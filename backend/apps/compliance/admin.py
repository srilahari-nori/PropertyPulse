import json

from bson import ObjectId
from django.contrib import admin
from django.utils.html import format_html

from core.mongo_client import get_compliance_collection

from .models import ComplianceDocument


@admin.register(ComplianceDocument)
class ComplianceDocumentAdmin(admin.ModelAdmin):
    """
    Manages the Postgres side of a compliance document only — file,
    document_type, expiry_date, which lease it belongs to. The MongoDB
    side is shown read-only (mongo_metadata_preview below) rather than
    made editable here: building a Django admin form that edits fields in
    a different, non-Django-managed database is real additional
    complexity the spec doesn't call for, since staff manage compliance
    documents primarily through the React frontend/API (Step 15's
    ComplianceDocumentSerializer), which is where create/read/delete
    against both databases is already implemented correctly.
    """

    list_display = ["original_filename", "document_type", "company", "lease", "expiry_date"]
    list_filter = ["company", "document_type"]
    search_fields = ["original_filename", "lease__tenant__last_name"]
    readonly_fields = [
        "created_at",
        "updated_at",
        "created_by",
        "updated_by",
        "mongo_document_id",
        "mongo_metadata_preview",
    ]

    @admin.display(description="MongoDB metadata (read-only)")
    def mongo_metadata_preview(self, obj):
        if not obj.mongo_document_id:
            return "—"
        document = get_compliance_collection().find_one({"_id": ObjectId(obj.mongo_document_id)})
        if document is None:
            return "No matching MongoDB document found."
        document.pop("_id", None)
        pretty = json.dumps(document, indent=2, default=str)
        return format_html("<pre>{}</pre>", pretty)
