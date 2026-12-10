from django.contrib import admin

from apps.adminpanel.models import AdminAuditLog


@admin.register(AdminAuditLog)
class AdminAuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "actor_email_snapshot", "target_user_id", "target_email")
    list_filter = ("action", "created_at")
    search_fields = ("target_email", "actor_email_snapshot", "reason")
    readonly_fields = (
        "actor",
        "actor_snapshot_id",
        "actor_email_snapshot",
        "target_user_id",
        "target_email",
        "action",
        "reason",
        "details",
        "created_at",
    )
    ordering = ("-created_at", "-id")

    def has_module_permission(self, request):
        return request.user.is_superuser or request.user.has_perm("accounts.view_audit_logs")

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
