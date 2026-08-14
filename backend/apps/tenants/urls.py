from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import MyTenantProfileView, TenantViewSet

app_name = "tenants"

router = DefaultRouter()
router.register("tenants", TenantViewSet, basename="tenant")

urlpatterns = [
    path("tenants/me/", MyTenantProfileView.as_view(), name="my-tenant-profile"),
] + router.urls
