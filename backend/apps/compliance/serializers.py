import json

from bson import ObjectId
from bson.decimal128 import Decimal128
from rest_framework import serializers

from core.mongo_client import get_compliance_collection
from core.validators import validate_upload_file

from .models import ComplianceDocument
from .mongo_models import DOCUMENT_TYPE_SCHEMAS, build_mongo_document


def _bson_to_json_safe(value):
    """
    Reverses mongo_models.py's _bson_safe() for API responses. That
    function converts Decimal -> Decimal128 on the way INTO MongoDB
    (Mongo's exact fixed-point type, chosen over float specifically to
    avoid losing precision on money fields like coverage_amount) — but
    MongoDB hands that same Decimal128 type back unchanged on read, and
    neither Python's json module nor DRF's own JSONEncoder know how to
    serialize it. Without this, get_metadata() below crashes with
    "Object of type Decimal128 is not JSON serializable" AFTER a document
    has already been successfully written to both databases — a genuinely
    confusing failure mode, since the upload itself succeeded; only the
    response back to the client blows up. datetime values need no
    conversion here — DRF's JSONEncoder already serializes those to
    ISO-8601 strings natively, unlike Decimal128.
    """
    if isinstance(value, Decimal128):
        return str(value.to_decimal())
    if isinstance(value, dict):
        return {key: _bson_to_json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_bson_to_json_safe(item) for item in value]
    return value


class JSONStringOrDictField(serializers.DictField):
    """
    ComplianceDocumentViewSet always receives multipart/form-data — a
    file upload is required on every request it handles — and multipart
    has no native way to encode a nested JSON object. The client
    (frontend/src/components/ComplianceDocumentUpload.jsx) sends
    extra_fields as ONE form field containing a JSON-encoded string, e.g.
    '{"inspection_date": "2025-06-01", ...}'.

    That alone isn't enough to make DictField accept it, which is the bug
    this class exists to fix. DictField overrides get_value() — the hook
    DRF calls BEFORE to_internal_value() to pull a field's raw value out
    of the request — to assume HTML form input uses bracket/dot notation
    for nested keys instead (extra_fields.inspection_date=...,
    extra_fields.inspector_name=..., one form field per key). Since this
    client sends a single field instead, DictField.get_value() finds no
    matching bracket-notation keys and silently returns an EMPTY dict —
    to_internal_value() below never even sees the raw string; it receives
    {} and happily validates it as a (wrong, empty) dict with no error.
    The failure this produces downstream is confusing precisely because
    it isn't a validation error on this field at all — it surfaces later,
    as "FireSafetyCertificate.__init__() missing 5 required arguments"
    from mongo_models.py's build_mongo_document(), which makes it look
    like a mongo_models.py problem when the actual bug is here.

    Overriding get_value() to bypass DictField's bracket-notation
    behavior entirely — falling back to plain Field.get_value(), a
    simple dictionary.get(self.field_name) — is what makes
    to_internal_value() actually receive the raw JSON string to decode.
    """

    def get_value(self, dictionary):
        return serializers.Field.get_value(self, dictionary)

    def to_internal_value(self, data):
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError as exc:
                raise serializers.ValidationError(f"extra_fields must be valid JSON: {exc}")
        return super().to_internal_value(data)


class ComplianceDocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(validators=[validate_upload_file])
    # The type-specific fields — inspection_date/certificate_number for a
    # fire safety cert, policy_number/coverage_amount for an insurance
    # policy, and so on. write_only because it's not a real model field;
    # validate() below checks its shape against the right dataclass in
    # mongo_models.py before anything touches either database.
    extra_fields = JSONStringOrDictField(write_only=True)
    # The MongoDB-side data, read back out for API responses — see
    # get_metadata() below. None if the paired Mongo document is somehow
    # missing (should never happen in normal operation, but a read path
    # should never 500 just because of that).
    metadata = serializers.SerializerMethodField()

    class Meta:
        model = ComplianceDocument
        fields = [
            "id",
            "lease",
            "document_type",
            "file",
            "original_filename",
            "content_type",
            "file_size",
            "expiry_date",
            "extra_fields",
            "metadata",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "original_filename",
            "content_type",
            "file_size",
            "expiry_date",
            "created_at",
        ]

    def get_metadata(self, obj):
        if not obj.mongo_document_id:
            return None
        document = get_compliance_collection().find_one({"_id": ObjectId(obj.mongo_document_id)})
        if document is None:
            return None
        document["id"] = str(document.pop("_id"))
        return _bson_to_json_safe(document)

    def validate(self, attrs):
        document_type = attrs.get("document_type")
        extra_fields = attrs.get("extra_fields", {})

        if document_type not in DOCUMENT_TYPE_SCHEMAS:
            raise serializers.ValidationError({"document_type": "Unknown document type."})

        try:
            # Validated here too (not just in create()) so a malformed
            # extra_fields payload fails with a 400 before ANY database
            # write happens — not after the file's already been saved to
            # disk and the Postgres row half-created. lease_id/company_id
            # are placeholders here; this call only exercises the
            # type-specific field validation, not the join keys.
            build_mongo_document(document_type, lease_id=0, company_id=0, extra_fields=extra_fields)
        except ValueError as exc:
            raise serializers.ValidationError({"extra_fields": str(exc)})

        return attrs

    def create(self, validated_data):
        extra_fields = validated_data.pop("extra_fields")
        uploaded_file = validated_data["file"]
        validated_data["original_filename"] = uploaded_file.name
        validated_data["content_type"] = uploaded_file.content_type
        validated_data["file_size"] = uploaded_file.size

        # `company` is already present here — CompanyScopedViewMixin.
        # perform_create() (core/mixins.py) calls serializer.save(company=
        # company), which merges it into validated_data before create()
        # runs. `lease` is a normal PrimaryKeyRelatedField, already
        # resolved to a Lease instance.
        company = validated_data["company"]
        lease = validated_data["lease"]

        mongo_document, expiry_date = build_mongo_document(
            validated_data["document_type"],
            lease_id=lease.id,
            company_id=company.id,
            extra_fields=extra_fields,
        )

        # Known limitation of polyglot persistence, stated plainly rather
        # than papered over: Postgres and MongoDB can't share a
        # transaction, so this insert and the Postgres row created by
        # super().create() below aren't atomic together. If the Postgres
        # write failed after this succeeded, the Mongo document would be
        # orphaned. Acceptable here because ComplianceDocument.
        # mongo_document_id is the only failure-prone step afterward (a
        # straightforward model save, not a second network call), but a
        # production system moving real money would want a reconciliation
        # job or an outbox pattern instead of this direct two-step write.
        inserted = get_compliance_collection().insert_one(mongo_document)

        validated_data["mongo_document_id"] = str(inserted.inserted_id)
        validated_data["expiry_date"] = expiry_date
        return super().create(validated_data)
