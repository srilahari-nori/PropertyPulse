from rest_framework import serializers

from apps.properties.serializers import UnitSerializer
from apps.tenants.serializers import TenantSerializer
from core.validators import validate_upload_file

from .models import Lease, LeaseDocument


class LeaseDocumentSerializer(serializers.ModelSerializer):
    # Declared explicitly (rather than relying on DRF's auto-generated
    # FileField from the model) so the shared upload validator is
    # guaranteed to run here regardless of DRF's own field-introspection
    # behaviour — this is a security control, not something to leave to
    # framework defaults.
    file = serializers.FileField(validators=[validate_upload_file])

    class Meta:
        model = LeaseDocument
        fields = [
            "id",
            "lease",
            "file",
            "original_filename",
            "content_type",
            "file_size",
            "category",
            "expiry_date",
            "created_at",
        ]
        read_only_fields = ["id", "original_filename", "content_type", "file_size", "created_at"]

    def create(self, validated_data):
        # original_filename/content_type/file_size come from the upload
        # itself, not from client-supplied fields — a client sending
        # multipart form data could otherwise claim any filename or MIME
        # type it wanted alongside the real file bytes.
        uploaded_file = validated_data["file"]
        validated_data["original_filename"] = uploaded_file.name
        validated_data["content_type"] = uploaded_file.content_type
        validated_data["file_size"] = uploaded_file.size
        return super().create(validated_data)


class LeaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lease
        fields = [
            "id",
            "tenant",
            "unit",
            "start_date",
            "end_date",
            "monthly_rent",
            "security_deposit",
            "status",
            "renewed_from",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "status", "renewed_from", "created_at", "updated_at"]


class LeaseDetailSerializer(LeaseSerializer):
    """
    Detail view: nests the full tenant/unit objects (not just their IDs)
    and the lease's documents, for the lease detail page. List responses
    use the plain LeaseSerializer above to stay lightweight when returning
    many leases at once.
    """

    tenant = TenantSerializer(read_only=True)
    unit = UnitSerializer(read_only=True)
    documents = LeaseDocumentSerializer(many=True, read_only=True)
    renewals = serializers.PrimaryKeyRelatedField(many=True, read_only=True)

    class Meta(LeaseSerializer.Meta):
        fields = LeaseSerializer.Meta.fields + ["documents", "renewals"]
