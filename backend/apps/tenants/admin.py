from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import Tenant


@admin.register(Tenant)
class TenantAdmin(SimpleHistoryAdmin):
    # SimpleHistoryAdmin (instead of plain admin.ModelAdmin) adds a
    # "History" button to the tenant's admin page, listing every past
    # version of this row with who changed it and when — the audit trail
    # the spec calls for, browsable without writing any extra views.
    list_display = ["full_name", "company", "email", "phone", "user"]
    list_filter = ["company"]
    search_fields = ["first_name", "last_name", "email", "phone"]
    readonly_fields = ["created_at", "updated_at", "created_by", "updated_by"]

    # Deliberately empty here, not omitted: apps/leases/admin.py appends
    # LeaseInline to this exact list at import time (Django loads apps in
    # INSTALLED_APPS order, and leases comes after tenants), which is how
    # "inline editing of leases under a tenant" gets satisfied without
    # tenants/admin.py importing the leases app — that would be a forward
    # dependency the wrong way round, since leases naturally depends on
    # tenants (a Lease has a tenant FK), not the other way around.
    inlines = []

    @admin.display(description="Name")
    def full_name(self, obj):
        return obj.full_name

    def save_formset(self, request, form, formset, change):
        # Generic across whatever CompanyScoped inline ends up attached
        # here (currently LeaseInline, added by apps/leases/admin.py) —
        # same "stamp company from the parent" pattern as
        # PropertyAdmin.save_formset in apps/properties/admin.py, kept
        # generic (hasattr check) rather than hardcoding "Lease" so it
        # doesn't need editing again if another inline is added later.
        instances = formset.save(commit=False)
        for instance in instances:
            if hasattr(instance, "company_id") and not instance.company_id:
                instance.company = form.instance.company
            instance.save()
        formset.save_m2m()
