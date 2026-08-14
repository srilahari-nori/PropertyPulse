from rest_framework import serializers

from .models import Property, Unit


class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = [
            "id",
            "property",
            "unit_number",
            "floor",
            "bedrooms",
            "bathrooms",
            "square_feet",
            "monthly_rent",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PropertySerializer(serializers.ModelSerializer):
    unit_count = serializers.IntegerField(source="units.count", read_only=True)

    class Meta:
        model = Property
        fields = [
            "id",
            "name",
            "property_type",
            "address_line1",
            "address_line2",
            "city",
            "state",
            "postal_code",
            "country",
            "notes",
            "unit_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PropertyDetailSerializer(PropertySerializer):
    """Adds the full nested unit list — used for the property detail page,
    not the list page, so listing properties doesn't pull every unit row
    for every property in one response."""

    units = UnitSerializer(many=True, read_only=True)

    class Meta(PropertySerializer.Meta):
        fields = PropertySerializer.Meta.fields + ["units"]
