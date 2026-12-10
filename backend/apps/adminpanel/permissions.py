from rest_framework.permissions import BasePermission

ADMIN_PERMISSION_CODENAMES = (
    "view_admin_dashboard",
    "view_users",
    "manage_users",
    "block_users",
    "delete_users",
    "view_audit_logs",
    "manage_admin_roles",
)


class HasAdminPermission(BasePermission):
    """Require staff status and the action-specific Django permission."""

    message = "У вас немає прав для цієї адміністративної дії."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if user.is_superuser:
            return True
        if not user.is_staff:
            return False

        if getattr(view, "superuser_only", False):
            return False

        permission_map = getattr(view, "permission_by_method", {})
        required = permission_map.get(request.method) or getattr(view, "admin_permission", None)
        if required:
            return user.has_perm(f"accounts.{required}")
        return any(user.has_perm(f"accounts.{code}") for code in ADMIN_PERMISSION_CODENAMES)
