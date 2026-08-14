"""
Exercises tasks/deadline_scanner.py directly — calling the task function
itself, not .delay() — which runs it synchronously in-process exactly
like calling any other Python function, with no Celery worker or broker
needed. Requires a REAL Redis connection though: the scanner writes
through Django's cache framework (django_redis.cache.RedisCache —
settings/base.py's CACHES), and these tests exist specifically to check
WHAT gets cached and WHERE, which a mock would just assume rather than
verify.

Every direct ORM read below uses Model.all_objects rather than
Model.objects — see core/mixins.py's CompanyScoped docstring, and the
comment on this pattern first introduced in tests/test_leases.py: the
scanner itself explicitly clears the thread-local company in its own
`finally` block when it finishes (core/managers.py's fail-safe design),
so by the time a test asserts on persisted state after calling it, the
default scoped manager would incorrectly see "no company" and return
nothing — not because the data isn't there, but because nothing in the
test's own thread currently claims a company to see.
"""

from datetime import date, timedelta

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Company, User
from apps.compliance.models import ComplianceDocument
from apps.leases.models import Lease
from apps.notifications.models import Notification
from apps.properties.models import Property, Unit
from apps.tenants.models import Tenant
from tasks.deadline_scanner import scan_for_expiring_deadlines

TEST_PASSWORD = "testpass123"


class DeadlineScannerTests(APITestCase):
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

    def tearDown(self):
        # Same reasoning as test_compliance.py's MongoDB cleanup: Django's
        # per-test transaction rollback covers Postgres, not Redis.
        cache.delete(f"dashboard:deadlines:{self.company.id}")

    def _create_lease(self, days_until_expiry):
        return Lease.objects.create(
            company=self.company,
            tenant=self.tenant,
            unit=self.unit,
            start_date=date.today() - timedelta(days=300),
            end_date=date.today() + timedelta(days=days_until_expiry),
            monthly_rent="1200.00",
            status=Lease.Status.ACTIVE,
        )

    def test_scan_creates_notification_for_expiring_lease(self):
        lease = self._create_lease(days_until_expiry=10)

        scan_for_expiring_deadlines()

        notification = Notification.all_objects.get(
            lease=lease, notification_type=Notification.NotificationType.LEASE_EXPIRY
        )
        self.assertEqual(notification.expiry_cycle_date, lease.end_date)
        self.assertEqual(notification.company_id, self.company.id)
        self.assertFalse(notification.is_read)

    def test_scan_ignores_leases_outside_the_window(self):
        far_future_lease = self._create_lease(days_until_expiry=365)

        scan_for_expiring_deadlines()

        self.assertFalse(
            Notification.all_objects.filter(
                lease=far_future_lease,
                notification_type=Notification.NotificationType.LEASE_EXPIRY,
            ).exists()
        )

    def test_scan_is_idempotent(self):
        """
        The requirement the spec is most explicit about: "If Celery runs
        it twice due to a retry the second run must detect that
        notifications already exist... and skip creation." Runs the exact
        same scan twice and asserts exactly one notification exists
        afterward, not two — this is what
        Notification.Meta.constraints (apps/notifications/models.py)
        combined with get_or_create() in the scanner actually guarantees.
        """
        self._create_lease(days_until_expiry=10)

        scan_for_expiring_deadlines()
        first_run_count = Notification.all_objects.count()
        scan_for_expiring_deadlines()
        second_run_count = Notification.all_objects.count()

        self.assertEqual(first_run_count, 1)
        self.assertEqual(second_run_count, 1)

    def test_lease_and_compliance_document_notifications_on_same_lease_dont_collide(self):
        """
        Directly exercises the constraint fix from
        apps/notifications/models.py: a lease with BOTH its own
        lease-expiry notification AND a compliance document's expiry
        notification must produce TWO separate Notification rows, not one
        silently swallowed by an overly broad unique constraint.
        """
        lease = self._create_lease(days_until_expiry=10)
        ComplianceDocument.objects.create(
            company=self.company,
            lease=lease,
            document_type="fire_safety_certificate",
            file="compliance_documents/fake.pdf",
            original_filename="fake.pdf",
            content_type="application/pdf",
            file_size=10,
            expiry_date=date.today() + timedelta(days=5),
            mongo_document_id="000000000000000000000000",
        )

        scan_for_expiring_deadlines()

        lease_notifications = Notification.all_objects.filter(lease=lease)
        self.assertEqual(lease_notifications.count(), 2)
        self.assertTrue(
            lease_notifications.filter(
                notification_type=Notification.NotificationType.LEASE_EXPIRY
            ).exists()
        )
        self.assertTrue(
            lease_notifications.filter(
                notification_type=Notification.NotificationType.COMPLIANCE_DOCUMENT_EXPIRY
            ).exists()
        )

    def test_scan_populates_dashboard_cache(self):
        lease = self._create_lease(days_until_expiry=10)

        scan_for_expiring_deadlines()

        response = self.client.get(reverse("notifications:dashboard-summary"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["expiring_leases"]), 1)
        self.assertEqual(response.data["expiring_leases"][0]["lease_id"], lease.id)
        self.assertIsNotNone(response.data["generated_at"])

    def test_dashboard_summary_returns_empty_shape_before_first_scan(self):
        response = self.client.get(reverse("notifications:dashboard-summary"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["expiring_leases"], [])
        self.assertIsNone(response.data["generated_at"])

    def test_staff_can_mark_notification_as_read_but_not_change_its_message(self):
        lease = self._create_lease(days_until_expiry=10)
        scan_for_expiring_deadlines()
        notification = Notification.all_objects.get(lease=lease)

        url = reverse("notifications:notification-detail", kwargs={"pk": notification.id})
        response = self.client.patch(url, {"is_read": True, "message": "tampered"})

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)
        # message is read_only on NotificationSerializer — DRF silently
        # ignores extra fields marked read_only rather than erroring, so
        # this checks the value genuinely wasn't overwritten.
        self.assertNotEqual(notification.message, "tampered")
