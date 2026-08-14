from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import CompanyScopedViewMixin
from core.permissions import IsStaffUser, IsTenantUser

from .models import Tenant
from .serializers import TenantSerializer


class TenantViewSet(CompanyScopedViewMixin, viewsets.ModelViewSet):
    """Staff-only CRUD on tenant records. See views.py's note in
    apps/properties for why get_queryset() is a method, not a class
    attribute — the same reasoning applies to every CompanyScoped model."""

    serializer_class = TenantSerializer
    permission_classes = [IsStaffUser]
    filterset_fields = ["email"]

    def get_queryset(self):
        return Tenant.objects.all()


class MyTenantProfileView(CompanyScopedViewMixin, APIView):
    """
    Tenant-portal self-service: a logged-in tenant fetching their own
    record. IsTenantUser (not IsStaffUser) gates this — staff use
    TenantViewSet above instead. Scoped implicitly: Tenant.objects is
    already filtered to the tenant's own company by CompanyScopedViewMixin,
    and get_object_or_404 further narrows to the row whose `user` is this
    exact request.user, so one tenant can never fetch another's profile
    by guessing an ID (there's no ID in this URL at all — see urls.py).
    """

    permission_classes = [IsTenantUser]

    def get(self, request):
        tenant = get_object_or_404(Tenant, user=request.user)
        return Response(TenantSerializer(tenant).data)
