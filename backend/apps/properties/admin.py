from django.contrib import admin

from .models import Property, Unit


class UnitInline(admin.TabularInline):
    """
    Satisfies "inline editing of units under a property" from the spec.
    `company` is intentionally left out of `fields` — Unit requires it
    (inherited from CompanyScoped, non-nullable), but it's set
    programmatically in PropertyAdmin.save_formset() below rather than
    shown as a per-row dropdown, since it must always match the parent
    property's own company.
    """

    model = Unit
    extra = 1
    fields = ["unit_number", "floor", "bedrooms", "bathrooms", "monthly_rent", "status"]


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ["name", "company", "city", "state", "property_type", "created_at"]
    list_filter = ["company", "property_type", "state"]
    search_fields = ["name", "city", "address_line1", "postal_code"]
    inlines = [UnitInline]
    readonly_fields = ["created_at", "updated_at", "created_by", "updated_by"]

    def save_formset(self, request, form, formset, change):
        # Units added through the inline don't go through
        # CompanyScopedViewMixin.perform_create (that's the DRF/API path
        # only) — so their `company` is stamped here explicitly, from the
        # parent Property, the same defense-in-depth idea as Unit.clean().
        instances = formset.save(commit=False)
        for instance in instances:
            if isinstance(instance, Unit) and not instance.company_id:
                instance.company = form.instance.company
            instance.save()
        formset.save_m2m()


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    """
    Direct, filterable access to units, in addition to the inline above —
    useful when staff want to find one unit across every property rather
    than drilling into a specific property first.
    """

    list_display = ["unit_number", "property", "company", "status", "monthly_rent"]
    list_filter = ["company", "status"]
    search_fields = ["unit_number", "property__name"]
    readonly_fields = ["created_at", "updated_at", "created_by", "updated_by"]
