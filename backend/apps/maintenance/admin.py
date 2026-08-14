from django.contrib import admin

from .models import MaintenanceRequest


@admin.register(MaintenanceRequest)
class MaintenanceRequestAdmin(admin.ModelAdmin):
    list_display = ["title", "tenant", "unit", "company", "priority", "status", "assigned_to", "created_at"]
    list_filter = ["company", "status", "priority"]
    search_fields = ["title", "description", "tenant__first_name", "tenant__last_name", "unit__unit_number"]
    readonly_fields = ["created_at", "updated_at", "created_by", "updated_by"]
