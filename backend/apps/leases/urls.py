from rest_framework.routers import DefaultRouter

from .views import LeaseDocumentViewSet, LeaseViewSet

app_name = "leases"

router = DefaultRouter()
router.register("leases", LeaseViewSet, basename="lease")
router.register("lease-documents", LeaseDocumentViewSet, basename="lease-document")

urlpatterns = router.urls
