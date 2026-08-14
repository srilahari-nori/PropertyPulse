from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import DashboardSummaryView, NotificationViewSet

app_name = "notifications"

router = DefaultRouter()
router.register("notifications", NotificationViewSet, basename="notification")

urlpatterns = [
    path("dashboard-summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
] + router.urls
