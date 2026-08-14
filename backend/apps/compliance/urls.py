from rest_framework.routers import DefaultRouter

from .views import ComplianceDocumentViewSet

app_name = "compliance"

router = DefaultRouter()
router.register("compliance-documents", ComplianceDocumentViewSet, basename="compliance-document")

urlpatterns = router.urls
