from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Company, User

admin.site.site_header = "PropertyPulse Control Panel"
admin.site.site_title = "PropertyPulse Control Panel"
admin.site.index_title = "PropertyPulse Control Panel"
# Default is "/" — a 404 here, since Django serves no page at its own
# root. The real site is the React frontend, on an entirely different
# port/process (docker-compose.yml), so "View site" has to point there.
admin.site.site_url = "http://localhost:5173/"


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "is_active", "contact_email", "created_at"]
    list_filter = ["is_active"]
    search_fields = ["name", "slug", "contact_email"]
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ["created_at", "updated_at", "created_by", "updated_by"]


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """
    Extends Django's own UserAdmin (rather than plain ModelAdmin) so the
    battle-tested parts — password hashing on change, the "change
    password" link, permissions widgets — keep working. We only add
    `company` and `role` into the list view, filters, and the fieldsets
    Django's UserAdmin already defines.

    Note for reviewers: since Company/User aren't CompanyScoped, this list
    is never filtered by TenantAwareManager — a superuser here sees every
    company's users side by side, which is the point (see models.py).
    """

    list_display = DjangoUserAdmin.list_display + ("company", "role")
    list_filter = DjangoUserAdmin.list_filter + ("company", "role")
    search_fields = DjangoUserAdmin.search_fields + ("company__name",)

    fieldsets = DjangoUserAdmin.fieldsets + (
        ("PropertyPulse", {"fields": ("company", "role")}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("PropertyPulse", {"fields": ("company", "role")}),
    )
