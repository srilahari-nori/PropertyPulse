from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import UserSerializer


class HealthCheckView(APIView):
    """
    Unauthenticated liveness probe — the one endpoint (besides login) the
    spec calls out as exempt from JWT auth. Used by Docker healthchecks /
    uptime monitoring to confirm the Django process is up and able to
    respond, without needing credentials.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class MeView(APIView):
    """
    Returns the authenticated user's own profile, including their company
    and role. This is what the React frontend calls right after login to
    find out who's signed in and which UI (staff vs. tenant) to render —
    see frontend/src/hooks/useAuth.js.

    Deliberately a plain APIView, not wrapped in CompanyScopedViewMixin:
    it returns request.user directly rather than querying a CompanyScoped
    manager, so there's nothing for that mixin to scope here.
    """

    def get(self, request):
        return Response(UserSerializer(request.user).data)
