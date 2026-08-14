from django.core.exceptions import ValidationError
from django.db import models

from core.mixins import CompanyScoped


class Property(CompanyScoped):
    class PropertyType(models.TextChoices):
        RESIDENTIAL = "residential", "Residential"
        COMMERCIAL = "commercial", "Commercial"
        MIXED_USE = "mixed_use", "Mixed Use"

    name = models.CharField(max_length=255)
    property_type = models.CharField(
        max_length=20, choices=PropertyType.choices, default=PropertyType.RESIDENTIAL
    )
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100, default="United States")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "properties"
        # See core/mixins.py's CompanyScoped docstring: keeps
        # refresh_from_db(), FK access, and CASCADE deletes working
        # correctly even without a company in thread-local scope.
        base_manager_name = "all_objects"

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state})"


class Unit(CompanyScoped):
    class Status(models.TextChoices):
        VACANT = "vacant", "Vacant"
        OCCUPIED = "occupied", "Occupied"
        UNDER_MAINTENANCE = "under_maintenance", "Under Maintenance"

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="units")
    unit_number = models.CharField(max_length=50)
    floor = models.CharField(max_length=20, blank=True)
    bedrooms = models.PositiveSmallIntegerField(default=0)
    bathrooms = models.DecimalField(max_digits=3, decimal_places=1, default=1)
    square_feet = models.PositiveIntegerField(null=True, blank=True)
    monthly_rent = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.VACANT)

    class Meta:
        ordering = ["property", "unit_number"]
        unique_together = ["property", "unit_number"]
        verbose_name_plural = "units"
        base_manager_name = "all_objects"

    def clean(self):
        # Defense in depth on top of queryset scoping: a Unit's own
        # `company` (inherited from CompanyScoped) must always agree with
        # its parent Property's company. In normal use this can't drift —
        # the property dropdown is itself scoped to the current company —
        # but this catches it at the model layer if it ever does, e.g.
        # from a bad data migration or a management command.
        if self.property_id and self.company_id and self.property.company_id != self.company_id:
            raise ValidationError("A unit's company must match its property's company.")

    def __str__(self):
        return f"{self.property.name} - Unit {self.unit_number}"
