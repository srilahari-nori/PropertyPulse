"""
The most important test file in the project. Everything else in
core/managers.py, core/mixins.py, and core/middleware.py exists to
guarantee one property: Company A can never read or write Company B's
data. This file proves that guarantee holds through the REAL request
pipeline — JWT auth, CompanyScopedViewMixin, TenantAwareManager, all
wired together exactly as a real client would exercise them — not by
calling TenantAwareManager directly, which would only prove the manager
itself works in isolation, not that the rest of the stack actually uses
it correctly.

Wired into .github/workflows/ci.yml (Step 23) so this file runs, and must
pass, on every push — a regression here is exactly the kind of bug that
must fail the build, not get caught in review.
"""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Company, User
from apps.properties.models import Property, Unit
from apps.tenants.models import Tenant

TEST_PASSWORD = "testpass123"


class CrossTenantIsolationTests(APITestCase):
    def setUp(self):
        self.company_a = Company.objects.create(name="Company A", slug="company-a")
        self.company_b = Company.objects.create(name="Company B", slug="company-b")

        self.staff_a = User.objects.create_user(
            username="staff_a",
            password=TEST_PASSWORD,
            company=self.company_a,
            role=User.Role.STAFF,
        )
        self.staff_b = User.objects.create_user(
            username="staff_b",
            password=TEST_PASSWORD,
            company=self.company_b,
            role=User.Role.STAFF,
        )

        # Created directly through the ORM rather than via the API. This
        # still goes through TenantAwareManager (Property.objects is the
        # manager), but Manager.create() never calls get_queryset() at
        # all — see core/managers.py's docstring — so it works regardless
        # of what thread-local company state exists during test setup.
        self.property_a = Property.objects.create(
            company=self.company_a,
            name="Sunset Apartments",
            address_line1="123 Main St",
            city="Austin",
            state="TX",
            postal_code="78701",
        )

    def _authenticate_as(self, user):
        """
        Logs in through the REAL token endpoint (not
        force_authenticate()) so these tests exercise the actual JWT
        issuance path a real client would use, including
        djangorestframework-simplejwt itself — not just the view layer
        sitting on top of it.
        """
        response = self.client.post(
            reverse("accounts:token_obtain_pair"),
            {"username": user.username, "password": TEST_PASSWORD},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    def test_cross_tenant_read_returns_404_not_403_or_200(self):
        """
        THE core guarantee, and the specific status code matters: a 403
        would confirm the row exists but deny access to it — leaking its
        existence to an attacker probing IDs. A 200 would be the
        isolation failure itself. 404 is what TenantAwareManager produces
        naturally, because Company A's property genuinely isn't part of
        Company B's queryset at all — there's nothing to "deny access
        to", the row simply isn't there from Company B's point of view.
        """
        self._authenticate_as(self.staff_b)

        url = reverse("properties:property-detail", kwargs={"pk": self.property_a.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_cross_tenant_list_excludes_other_companys_rows(self):
        """
        Defense in depth beyond the single-object test above: the LIST
        endpoint must not leak Company A's property either — e.g. via a
        bug that correctly scopes retrieve() but not list(), which a test
        that only checks the detail endpoint would miss entirely.
        """
        self._authenticate_as(self.staff_b)

        url = reverse("properties:property-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        returned_ids = [row["id"] for row in response.data["results"]]
        self.assertNotIn(self.property_a.id, returned_ids)

    def test_same_company_access_still_works(self):
        """
        Sanity check on the other direction: isolation must not be so
        aggressive that it blocks legitimate same-company access. Without
        this test, a broken TenantAwareManager that always returns
        .none() would make every cross-tenant test above pass for the
        wrong reason.
        """
        self._authenticate_as(self.staff_a)

        url = reverse("properties:property-detail", kwargs={"pk": self.property_a.pk})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.property_a.id)

    def test_cannot_create_lease_against_another_companys_records(self):
        """
        A crafted write, not just a read: Company B staff attempts to
        create a Lease against Company A's own tenant/unit IDs (e.g.
        guessed by enumerating small integers). This must fail validation
        — proving isolation extends to writes made via foreign keys, not
        only to direct object lookups. No bespoke cross-tenant check is
        needed to make this pass: DRF auto-generates tenant/unit as
        PrimaryKeyRelatedFields whose validation queryset is
        Tenant.objects.all() / Unit.objects.all(), already scoped to
        Company B by TenantAwareManager by the time this request's
        serializer validates it — see apps/leases/views.py's
        LeaseViewSet docstring for the full explanation of why that's
        true and not a coincidence.
        """
        unit_a = Unit.objects.create(
            company=self.company_a,
            property=self.property_a,
            unit_number="101",
            monthly_rent="1500.00",
        )
        tenant_a = Tenant.objects.create(
            company=self.company_a,
            first_name="Alice",
            last_name="Anderson",
            email="alice@example.com",
        )

        self._authenticate_as(self.staff_b)

        url = reverse("leases:lease-list")
        response = self.client.post(
            url,
            {
                "tenant": tenant_a.id,
                "unit": unit_a.id,
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
                "monthly_rent": "1500.00",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_superuser_sees_both_companies_in_admin(self):
        """
        The other half of the design, deliberately checked in the same
        file as the isolation tests above: bypass mode for superusers
        (core/middleware.py) must keep working even as isolation for
        everyone else is enforced. Hits /admin/, not the JWT API, since
        that's the surface superusers actually use — see
        apps/accounts/models.py's User docstring.
        """
        User.objects.create_superuser(
            username="root", password=TEST_PASSWORD, email="root@example.com"
        )
        self.client.login(username="root", password=TEST_PASSWORD)

        response = self.client.get(reverse("admin:properties_property_changelist"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, self.property_a.name)
