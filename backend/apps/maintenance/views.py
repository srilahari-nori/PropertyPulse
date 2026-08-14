from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, viewsets

from apps.tenants.models import Tenant
from core.mixins import CompanyScopedViewMixin
from core.permissions import IsOwnerTenantOrStaff, IsStaffUser, IsTenantUser

from .models import MaintenanceRequest
from .serializers import MaintenanceRequestSerializer


class TenantMaintenanceRequestViewSet(
    CompanyScopedViewMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """
    Tenant-facing surface: submit a new request, list/retrieve only their
    own. This is the literal "separate views for tenants (submit and
    track own requests) and staff (view all, update status)" from the
    spec — implemented as two distinct viewsets, not one shared viewset
    with if-else role branching. No update or destroy action exists here
    at all, which is a stronger guarantee than a permission check would
    be: there's no endpoint a tenant could call to change a request's
    status even if a permission class had a bug, because the capability
    to update simply isn't wired into this class's mixins.
    """

    serializer_class = MaintenanceRequestSerializer
    permission_classes = [IsTenantUser, IsOwnerTenantOrStaff]
    filterset_fields = ["status", "priority"]

    def get_queryset(self):
        # Belt-and-braces on top of IsOwnerTenantOrStaff's object-level
        # check: the list endpoint itself is narrowed to this tenant's
        # own requests, not just individual retrieve() calls.
        return (
            MaintenanceRequest.objects.filter(tenant__user=self.request.user)
            .select_related("unit")
        )

    def perform_create(self, serializer):
        tenant = get_object_or_404(Tenant, user=self.request.user)
        serializer.save(
            company=self.request.user.company,
            tenant=tenant,
            status=MaintenanceRequest.Status.SUBMITTED,
        )


class StaffMaintenanceRequestViewSet(
    CompanyScopedViewMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Staff-facing surface: view every maintenance request in their
    company, update status/priority/assigned_to. No create — staff manage
    tenant-submitted requests, they don't submit new ones as if they were
    a tenant. No destroy — a maintenance request is a record of something
    that happened, not something staff should be able to erase outright.
    """

    serializer_class = MaintenanceRequestSerializer
    permission_classes = [IsStaffUser]
    filterset_fields = ["status", "priority", "unit", "assigned_to"]

    def get_queryset(self):
        return MaintenanceRequest.objects.select_related("tenant", "unit", "assigned_to").all()

    def perform_update(self, serializer):
        # Auto-stamp resolved_at the moment a request transitions to
        # COMPLETED, rather than requiring staff to set a timestamp by
        # hand — and only the first time, so re-saving an already-completed
        # request doesn't keep bumping the resolution time.
        becoming_completed = (
            serializer.validated_data.get("status") == MaintenanceRequest.Status.COMPLETED
            and serializer.instance.resolved_at is None
        )
        if becoming_completed:
            serializer.save(resolved_at=timezone.now())
        else:
            serializer.save()
