"""
Covers Lease CRUD through the API and, most importantly, the renewal
mechanism from apps/leases/models.py's Lease.renewed_from docstring:
"historical lease records must be preserved on renewal, never
overwritten." A bug that made renew() mutate end_date on the existing row
in place, instead of creating a new one, would still return
sensible-looking API responses and pass every other lease test — these
tests check for that specific failure mode directly, by re-reading the
original row from the database after a renewal and asserting it's
untouched.
"""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Company, User
from apps.leases.models import Lease
from apps.properties.models import Property, Unit
from apps.tenants.models import Tenant

TEST_PASSWORD = "testpass123"


class LeaseRenewalTests(APITestCase):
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

        response = self.client.post(
            reverse("accounts:token_obtain_pair"),
            {"username": "staff", "password": TEST_PASSWORD},
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    def _create_lease(self, start_date="2025-01-01", end_date="2025-12-31", monthly_rent="1200.00"):
        response = self.client.post(
            reverse("leases:lease-list"),
            {
                "tenant": self.tenant.id,
                "unit": self.unit.id,
                "start_date": start_date,
                "end_date": end_date,
                "monthly_rent": monthly_rent,
            },
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        return response.data

    def test_create_lease(self):
        data = self._create_lease()
        # .all_objects, not .objects: this test runs in the SAME thread
        # as the API call above, and by the time self.client.post()
        # returns, that request's own finalize_response() has already
        # cleared the thread-local company (core/mixins.py's
        # CompanyScopedViewMixin) — so Lease.objects (TenantAwareManager)
        # would fail closed to "not found" here even though the row
        # genuinely exists. all_objects is the project's documented
        # escape hatch for exactly this: direct ORM assertions in test
        # code, which are trusted and don't need tenant scoping applied
        # to their OWN reads. See core/mixins.py's CompanyScoped docstring.
        lease = Lease.all_objects.get(pk=data["id"])

        self.assertEqual(lease.status, Lease.Status.ACTIVE)
        self.assertEqual(lease.company_id, self.company.id)
        # Confirms TimeStampedModel.save() (core/mixins.py) actually ran
        # and stamped the authenticated user, not just that the row
        # happens to have the right company by coincidence.
        self.assertEqual(lease.created_by_id, self.staff.id)

    def test_renewal_preserves_original_lease_unchanged(self):
        """The core guarantee this file exists to check."""
        original = self._create_lease(end_date="2025-12-31", monthly_rent="1200.00")
        original_lease = Lease.all_objects.get(pk=original["id"])

        url = reverse("leases:lease-renew", kwargs={"pk": original["id"]})
        response = self.client.post(url, {"end_date": "2026-12-31", "monthly_rent": "1300.00"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        original_lease.refresh_from_db()
        self.assertEqual(str(original_lease.end_date), "2025-12-31")
        self.assertEqual(str(original_lease.monthly_rent), "1200.00")
        self.assertEqual(original_lease.status, Lease.Status.RENEWED)

    def test_renewal_creates_new_linked_lease_row(self):
        original = self._create_lease(end_date="2025-12-31", monthly_rent="1200.00")

        url = reverse("leases:lease-renew", kwargs={"pk": original["id"]})
        response = self.client.post(url, {"end_date": "2026-12-31", "monthly_rent": "1300.00"})
        new_lease_id = response.data["id"]

        self.assertNotEqual(new_lease_id, original["id"])

        new_lease = Lease.all_objects.get(pk=new_lease_id)
        self.assertEqual(new_lease.renewed_from_id, original["id"])
        self.assertEqual(str(new_lease.end_date), "2026-12-31")
        self.assertEqual(str(new_lease.monthly_rent), "1300.00")
        self.assertEqual(new_lease.status, Lease.Status.ACTIVE)
        # The renewal continues the SAME tenancy — same tenant, same unit
        # — it's not treated as an unrelated new lease.
        self.assertEqual(new_lease.tenant_id, self.tenant.id)
        self.assertEqual(new_lease.unit_id, self.unit.id)

    def test_renewal_requires_end_date(self):
        original = self._create_lease()
        url = reverse("leases:lease-renew", kwargs={"pk": original["id"]})

        response = self.client.post(url, {})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_editing_a_lease_is_captured_in_history(self):
        """
        django-simple-history's side of the audit trail — distinct from
        renewal (a whole new row): an in-place correction to an EXISTING
        lease must appear as a new HistoricalLease snapshot, not silently
        overwrite the only record of what the value used to be.
        """
        original = self._create_lease(monthly_rent="1200.00")
        lease = Lease.all_objects.get(pk=original["id"])

        self.assertEqual(lease.history.count(), 1)  # the initial create

        url = reverse("leases:lease-detail", kwargs={"pk": original["id"]})
        response = self.client.patch(url, {"monthly_rent": "1250.00"})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

        self.assertEqual(lease.history.count(), 2)
        old_record, new_record = lease.history.order_by("history_date").all()
        self.assertEqual(str(old_record.monthly_rent), "1200.00")
        self.assertEqual(str(new_record.monthly_rent), "1250.00")

    def test_tenant_role_cannot_access_staff_lease_endpoint(self):
        User.objects.create_user(
            username="tenant_user",
            password=TEST_PASSWORD,
            company=self.company,
            role=User.Role.TENANT,
        )
        response = self.client.post(
            reverse("accounts:token_obtain_pair"),
            {"username": "tenant_user", "password": TEST_PASSWORD},
        )
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

        response = self.client.get(reverse("leases:lease-list"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
