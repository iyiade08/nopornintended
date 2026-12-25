from django.urls import path

from .views import AdminLoginAPIView, AdminLogoutAPIView, AdminVideoDashboardAPIView


urlpatterns = [
    path("login/", AdminLoginAPIView.as_view(), name="admin-dashboard-login"),
    path("logout/", AdminLogoutAPIView.as_view(), name="admin-dashboard-logout"),
    path("videos/", AdminVideoDashboardAPIView.as_view(), name="admin-dashboard-videos"),
]
