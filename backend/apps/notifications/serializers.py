from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "notification_type",
            "lease",
            "compliance_document",
            "expiry_cycle_date",
            "message",
            "is_read",
            "created_at",
        ]
        # is_read is the ONLY field the API can ever write. Everything
        # else describes what the scanner found and is system-generated —
        # letting a client edit a notification's own message or
        # expiry_cycle_date after the fact would let it misrepresent what
        # was actually detected.
        read_only_fields = [
            "id",
            "notification_type",
            "lease",
            "compliance_document",
            "expiry_cycle_date",
            "message",
            "created_at",
        ]
