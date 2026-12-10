from django.urls import path

from apps.adminpanel.views import (
    AdminAccessView,
    AdminAuditLogView,
    AdminDashboardView,
    AdminUserActivityView,
    AdminUserBlockView,
    AdminUserDetailView,
    AdminUserListView,
    AdminUserRoleView,
    AdminUserUnblockView,
)

urlpatterns = [
    path("access/", AdminAccessView.as_view(), name="admin-access"),
    path("dashboard/", AdminDashboardView.as_view(), name="admin-dashboard"),
    path("users/", AdminUserListView.as_view(), name="admin-users"),
    path("users/<int:user_id>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path("users/<int:user_id>/activity/", AdminUserActivityView.as_view(), name="admin-user-activity"),
    path("users/<int:user_id>/block/", AdminUserBlockView.as_view(), name="admin-user-block"),
    path("users/<int:user_id>/unblock/", AdminUserUnblockView.as_view(), name="admin-user-unblock"),
    path("users/<int:user_id>/role/", AdminUserRoleView.as_view(), name="admin-user-role"),
    path("audit-log/", AdminAuditLogView.as_view(), name="admin-audit-log"),
]
