from rest_framework import serializers

from .models import Company, User


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ["id", "name", "slug", "contact_email", "is_active"]
        # Read-only from the API: companies are onboarded by superusers
        # through the admin, never self-service through the frontend.
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    company = CompanySerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "company",
            "is_superuser",
        ]
        read_only_fields = fields
