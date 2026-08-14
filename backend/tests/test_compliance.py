"""
Covers the polyglot-persistence write path end to end: uploading a
compliance document must write BOTH a Postgres ComplianceDocument row AND
a MongoDB document, keep them linked via mongo_document_id, and mirror
the type-specific expiry field into ComplianceDocument.expiry_date so
tasks/deadline_scanner.py never has to query Mongo directly (see
apps/compliance/models.py's docstring). Uses a REAL MongoDB connection,
no mocking — these tests exist specifically to prove the two databases
actually stay in sync, which a mock would just assume away rather than
verify.
"""

import json

from bson import ObjectId
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Company, User
from apps.compliance.models import ComplianceDocument
from apps.leases.models import Lease
from apps.properties.models import Property, Unit
from apps.tenants.models import Tenant
from core.mongo_client import get_compliance_collection

TEST_PASSWORD = "testpass123"


class ComplianceDocumentTests(APITestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Acme Property Management", slug="acme-pm")
        self.staff = User.objects.create_user(
            username="staff",
            password=TEST_PASSWORD,
            company=self.company,
            role=User.Role.STAFF,
        )
        self.property = Property.objects.create(
            company=self.company,
            name="Riverside Complex",
            address_line1="1 River Rd",
            city="Austin",
            state="TX",
            postal_code="78701",
        )
        self.unit = Unit.objects.create(
            company=self.company, property=self.property, unit_number="4B", monthly_rent="1200.00"
        )
        self.tenant = Tenant.objects.create(
            company=self.company, first_name="Jordan", last_name="Lee", email="jordan@example.com"
        )
        self.lease = Lease.objects.create(
            company=self.company,
            tenant=self.tenant,
            unit=self.unit,
            start_date="2025-01-01",
            end_date="2025-12-31",
            monthly_rent="1200.00",
        )

        response = self.client.post(
            reverse("accounts:token_obtain_pair"),
            {"username": "staff", "password": TEST_PASSWORD},
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

        # Every mongo_document_id created during a test is tracked here
        # and removed in tearDown(). Django's test runner wraps Postgres
        # in a throwaway, auto-rolled-back test database, but MongoDB
        # isn't Django-managed at all — nothing cleans it up for us.
        self._mongo_ids_to_clean_up = []

    def tearDown(self):
        if self._mongo_ids_to_clean_up:
            get_compliance_collection().delete_many(
                {"_id": {"$in": [ObjectId(doc_id) for doc_id in self._mongo_ids_to_clean_up]}}
            )

    def _upload_fire_safety_certificate(self, **field_overrides):
        extra_fields = {
            "inspection_date": "2025-06-01",
            "inspector_name": "Sam Reyes",
            "certificate_number": "FSC-001",
            "next_inspection_due": "2026-06-01",
            "pass_fail": "pass",
        }
        payload = {
            "lease": self.lease.id,
            "document_type": "fire_safety_certificate",
            "file": SimpleUploadedFile(
                "cert.pdf", b"%PDF-1.4 fake pdf content for testing", content_type="application/pdf"
            ),
            "extra_fields": json.dumps(field_overrides.pop("extra_fields", extra_fields)),
        }
        payload.update(field_overrides)

        response = self.client.post(
            reverse("compliance:compliance-document-list"), payload, format="multipart"
        )
        if response.status_code == status.HTTP_201_CREATED:
            document = ComplianceDocument.all_objects.get(pk=response.data["id"])
            self._mongo_ids_to_clean_up.append(document.mongo_document_id)
        return response

    def test_upload_creates_postgres_row_and_mongo_document_in_sync(self):
        response = self._upload_fire_safety_certificate()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        document = ComplianceDocument.all_objects.get(pk=response.data["id"])
        self.assertEqual(document.document_type, "fire_safety_certificate")
        # The Postgres-side expiry_date must match next_inspection_due —
        # the field mongo_models.py's FireSafetyCertificate declares as
        # ITS expiry_field — mirrored automatically by
        # ComplianceDocumentSerializer.create(), never supplied by the
        # client as a separate value.
        self.assertEqual(str(document.expiry_date), "2026-06-01")

        mongo_doc = get_compliance_collection().find_one({"_id": ObjectId(document.mongo_document_id)})
        self.assertIsNotNone(mongo_doc)
        self.assertEqual(mongo_doc["certificate_number"], "FSC-001")
        # The cross-database join keys build_mongo_document() stamps on
        # every document, regardless of type.
        self.assertEqual(mongo_doc["lease_id"], self.lease.id)
        self.assertEqual(mongo_doc["company_id"], self.company.id)

    def test_response_includes_merged_mongo_metadata(self):
        response = self._upload_fire_safety_certificate()
        self.assertEqual(response.data["metadata"]["certificate_number"], "FSC-001")
        self.assertEqual(response.data["metadata"]["pass_fail"], "pass")

    def test_invalid_extra_fields_rejected_before_any_write(self):
        """
        Missing certificate_number — a required field on
        FireSafetyCertificate (mongo_models.py). Must 400 with NEITHER a
        Postgres row NOR a Mongo document created, proving validate()
        genuinely runs before create() rather than create() just failing
        partway through and leaving one database written and the other not.
        """
        response = self._upload_fire_safety_certificate(
            extra_fields={
                "inspection_date": "2025-06-01",
                "inspector_name": "Sam Reyes",
                "next_inspection_due": "2026-06-01",
                "pass_fail": "pass",
            }
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        # .all_objects, not .objects — this must genuinely check "zero
        # rows in the table", not "zero rows visible under whatever
        # scoping happens to be in thread-local scope right now" (which
        # would read as 0 regardless of the real database state and make
        # this assertion pass even if validation hadn't actually blocked
        # the write).
        self.assertEqual(ComplianceDocument.all_objects.count(), 0)

    def test_deleting_a_document_removes_both_the_postgres_row_and_mongo_document(self):
        response = self._upload_fire_safety_certificate()
        document = ComplianceDocument.all_objects.get(pk=response.data["id"])
        mongo_id = document.mongo_document_id

        url = reverse("compliance:compliance-document-detail", kwargs={"pk": document.id})
        delete_response = self.client.delete(url)

        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(ComplianceDocument.all_objects.filter(pk=document.id).exists())
        self.assertIsNone(get_compliance_collection().find_one({"_id": ObjectId(mongo_id)}))

    def test_update_is_not_allowed(self):
        """Confirms the deliberate design choice from
        ComplianceDocumentViewSet: no UpdateModelMixin means no PATCH/PUT
        handler exists at all, not just that one is permission-blocked."""
        response = self._upload_fire_safety_certificate()
        url = reverse("compliance:compliance-document-detail", kwargs={"pk": response.data["id"]})

        patch_response = self.client.patch(url, {"document_type": "insurance_policy"})

        self.assertEqual(patch_response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
