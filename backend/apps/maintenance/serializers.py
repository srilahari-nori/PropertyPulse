from rest_framework import serializers

from .models import MaintenanceRequest


class MaintenanceRequestSerializer(serializers.ModelSerializer):
    """
    Shared by both TenantMaintenanceRequestViewSet and
    StaffMaintenanceRequestViewSet (views.py) — the field-level shape is
    identical either way. What differs between "a tenant submitting a
    request" and "staff updating its status" is which HTTP verbs are even
    reachable on each viewset (tenant's has no update action at all), not
    which fields this serializer marks read-only — see views.py for why
    that's the stronger enforcement point.
    """

    class Meta:
        model = MaintenanceRequest
        fields = [
            "id",
            "tenant",
            "unit",
            "title",
            "description",
            "priority",
            "status",
            "assigned_to",
            "resolved_at",
            "created_at",
            "updated_at",
        ]
        # tenant is always set server-side (see
        # TenantMaintenanceRequestViewSet.perform_create) — never
        # client-writable, so a tenant can't submit a request "as" another
        # tenant even if they guessed a valid tenant ID.
        read_only_fields = ["id", "tenant", "resolved_at", "created_at", "updated_at"]
