from django.core.cache import cache
from rest_framework import mixins, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import CompanyScopedViewMixin
from core.permissions import IsStaffUser

from .models import Notification
from .serializers import NotificationSerializer


class NotificationViewSet(
    CompanyScopedViewMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Read + mark-as-read only. No create (notifications come exclusively
    from tasks/deadline_scanner.py) and no destroy (a notification is a
    record that the scanner detected something on a given date — erasing
    it would erase part of the audit trail the spec cares about for
    compliance/dispute purposes). NotificationSerializer's read_only_fields
    already restrict a PATCH to `is_read` alone, so no extra guarding is
    needed here beyond that.
    """

    serializer_class = NotificationSerializer
    permission_classes = [IsStaffUser]
    filterset_fields = ["notification_type", "is_read"]

    def get_queryset(self):
        return Notification.objects.select_related("lease", "compliance_document").all()


class DashboardSummaryView(CompanyScopedViewMixin, APIView):
    """
    Serves the dashboard's "upcoming deadlines" summary straight out of
    Redis — see tasks/deadline_scanner.py (Step 19) for what actually
    writes the dashboard:deadlines:{company_id} cache key, and
    settings/base.py's CACHES for the Redis-backed cache config this view
    reads through. Deliberately does NOT compute the summary itself: the
    entire point of pre-computing and caching it in the scanner is that a
    dashboard page load stays fast (a cache read) regardless of how many
    thousands of leases/documents exist — running the aggregate query
    here on every request would defeat that architecture decision.
    """

    permission_classes = [IsStaffUser]

    def get(self, request):
        cache_key = f"dashboard:deadlines:{request.user.company_id}"
        summary = cache.get(cache_key)
        if summary is None:
            # The scanner hasn't run yet for this company (e.g. it's
            # brand new) — return an explicit empty shape rather than a
            # 404 or 500, so the frontend doesn't need special-case error
            # handling just for "no data yet".
            summary = {"expiring_leases": [], "expiring_documents": [], "generated_at": None}
        return Response(summary)
