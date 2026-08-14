from rest_framework.routers import DefaultRouter

from .views import StaffMaintenanceRequestViewSet, TenantMaintenanceRequestViewSet

app_name = "maintenance"

router = DefaultRouter()
router.register("my-requests", TenantMaintenanceRequestViewSet, basename="my-maintenance-request")
router.register("requests", StaffMaintenanceRequestViewSet, basename="maintenance-request")

urlpatterns = router.urls
