from bson import ObjectId
from rest_framework import mixins, viewsets
from rest_framework.parsers import FormParser, MultiPartParser

from core.mixins import CompanyScopedViewMixin
from core.mongo_client import get_compliance_collection
from core.permissions import IsStaffUser

from .models import ComplianceDocument
from .serializers import ComplianceDocumentSerializer


class ComplianceDocumentViewSet(
    CompanyScopedViewMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """
    Deliberately built from individual mixins instead of ModelViewSet, to
    leave out update (PUT/PATCH): compliance documents are treated as
    immutable once uploaded. Real-world practice is to upload a
    superseding certificate rather than edit an existing one's recorded
    findings, and it avoids a second, easy-to-get-subtly-wrong code path
    for keeping a document's Postgres row and its paired MongoDB document
    in sync on update — create() and perform_destroy() already have to
    coordinate the two databases; a correct update() would need the same
    coordination for a feature nothing in the spec actually asks for.
    """

    serializer_class = ComplianceDocumentSerializer
    permission_classes = [IsStaffUser]
    parser_classes = [MultiPartParser, FormParser]
    filterset_fields = ["lease", "document_type"]

    def get_queryset(self):
        return ComplianceDocument.objects.select_related("lease").all()

    def perform_destroy(self, instance):
        # Without this, deleting the Postgres row would silently orphan
        # its MongoDB document forever — Postgres has no ON DELETE CASCADE
        # mechanism into a different database engine.
        if instance.mongo_document_id:
            get_compliance_collection().delete_one({"_id": ObjectId(instance.mongo_document_id)})
        instance.delete()
