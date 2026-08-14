from rest_framework import viewsets

from core.mixins import CompanyScopedViewMixin
from core.permissions import IsStaffUser

from .models import Property, Unit
from .serializers import PropertyDetailSerializer, PropertySerializer, UnitSerializer


class PropertyViewSet(CompanyScopedViewMixin, viewsets.ModelViewSet):
    """
    Staff-only CRUD on properties. Deliberately does NOT declare a
    class-level `queryset = Property.objects.all()` attribute — that line
    would be evaluated exactly once, at import time, when Django loads
    this module — long before any request (and therefore any company)
    exists. TenantAwareManager would see no thread-local company set at
    that moment and permanently bake in an empty queryset. get_queryset()
    below is called fresh on every request instead, by which point
    CompanyScopedViewMixin.initial() has already set the current company.
    """

    permission_classes = [IsStaffUser]
    filterset_fields = ["property_type", "city", "state"]

    def get_queryset(self):
        return Property.objects.all()

    def get_serializer_class(self):
        if self.action == "retrieve":
            return PropertyDetailSerializer
        return PropertySerializer


class UnitViewSet(CompanyScopedViewMixin, viewsets.ModelViewSet):
    serializer_class = UnitSerializer
    permission_classes = [IsStaffUser]
    filterset_fields = ["property", "status"]

    def get_queryset(self):
        return Unit.objects.select_related("property").all()
