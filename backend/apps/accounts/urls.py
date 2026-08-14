from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

app_name = "accounts"

urlpatterns = [
    # POST {username, password} -> {access, refresh}. Exempt from JWT auth
    # by nature — you don't need a token to obtain your first token.
    path("token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("health/", views.HealthCheckView.as_view(), name="health"),
    path("me/", views.MeView.as_view(), name="me"),
]
