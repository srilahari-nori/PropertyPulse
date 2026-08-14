from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from apps.tenants.admin import TenantAdmin

from .models import Lease, LeaseDocument


class LeaseDocumentInline(admin.TabularInline):
    model = LeaseDocument
    extra = 0
    fields = ["file", "category", "expiry_date", "original_filename", "content_type", "file_size"]
    readonly_fields = ["original_filename", "content_type", "file_size"]


@admin.register(Lease)
class LeaseAdmin(SimpleHistoryAdmin):
    list_display = ["tenant", "unit", "company", "status", "start_date", "end_date", "monthly_rent"]
    list_filter = ["company", "status"]
    search_fields = ["tenant__first_name", "tenant__last_name", "unit__unit_number"]
    readonly_fields = ["created_at", "updated_at", "created_by", "updated_by", "renewed_from"]
    inlines = [LeaseDocumentInline]


class LeaseInline(admin.TabularInline):
    """
    Satisfies "inline editing of leases under a tenant" from the spec.
    Registered onto TenantAdmin down below, in THIS file, rather than in
    apps/tenants/admin.py — see the long comment on TenantAdmin.inlines
    there for why the dependency has to run in this direction (leases
    depends on tenants, not the reverse, so importing Lease into
    tenants/admin.py would point the arrow backwards).
    """

    model = Lease
    fk_name = "tenant"
    extra = 0
    fields = ["unit", "start_date", "end_date", "monthly_rent", "status"]
    # Status changes through LeaseViewSet.renew() or the deadline scanner,
    # not by hand-editing a dropdown inline next to the tenant record.
    readonly_fields = ["status"]
    show_change_link = True


# Django loads apps in INSTALLED_APPS order (settings/base.py lists
# "apps.leases" after "apps.tenants"), so by the time this module-level
# line runs, TenantAdmin is already registered — this just appends to its
# existing (empty) inlines list before any admin page is ever rendered.
TenantAdmin.inlines = list(TenantAdmin.inlines) + [LeaseInline]
