from django.conf import settings
from django.db import models
from simple_history.models import HistoricalRecords

from core.mixins import CompanyScoped


class Tenant(CompanyScoped):
    """
    A person renting a unit. Deliberately has NO direct `unit` field —
    which unit (and for what period) a tenant occupies is a fact that
    belongs to Lease, not Tenant, because a tenant can move between units
    or renew across multiple lease periods over time, and the spec
    requires every one of those historical lease records to be preserved,
    never overwritten. See apps/leases/models.py.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tenant_profile",
        help_text=(
            "Login account for the tenant portal, if this tenant has been "
            "granted access. Null for tenants who don't use the portal. "
            "core/permissions.py's IsOwnerTenantOrStaff checks this field "
            "to confirm a logged-in tenant is looking at their own data."
        ),
    )
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    emergency_contact_name = models.CharField(max_length=255, blank=True)
    emergency_contact_phone = models.CharField(max_length=30, blank=True)
    notes = models.TextField(blank=True)

    # Full field-level audit trail — who changed what, when. Required by
    # the spec for both Tenant and Lease records, for dispute resolution
    # and regulatory compliance. Generates a shadow HistoricalTenant table
    # with one snapshot row per save(); see apps/tenants/admin.py for how
    # staff browse it, and apps/leases/models.py for the identical pattern
    # on Lease plus a fuller explanation of how simple_history works.
    history = HistoricalRecords()

    class Meta:
        ordering = ["last_name", "first_name"]
        base_manager_name = "all_objects"

    def __str__(self):
        return self.full_name

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"
