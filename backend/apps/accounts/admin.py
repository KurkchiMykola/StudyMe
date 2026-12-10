from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError

from apps.adminpanel.models import AdminAuditLog
from apps.adminpanel.serializers import get_admin_role
from apps.adminpanel.services import _role_snapshot, _write_audit
from apps.accounts.models import User, UserProfile


class StudyMeUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email",)


class StudyMeUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"


@admin.register(User)
class StudyMeUserAdmin(UserAdmin):
    add_form = StudyMeUserCreationForm
    form = StudyMeUserChangeForm
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "is_staff", "is_active")
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2", "is_staff", "is_superuser")}),
    )

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            if obj is None:
                return self.add_fieldsets
            return tuple(
                (name, {**options, "fields": tuple(field for field in options["fields"] if field != "is_active")})
                if name == "Permissions" else (name, options)
                for name, options in self.fieldsets
            )
        return (
            (None, {"fields": ("email",)}),
            ("Personal info", {"fields": ("first_name", "last_name")}),
            ("Important dates", {"fields": ("last_login", "date_joined")}),
        )

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        # Irreversible user deletion is available only through the audited API flow.
        return False

    def save_model(self, request, obj, form, change):
        if change:
            original = User.objects.get(pk=obj.pk)
            obj._admin_audit_before = {
                "role": _role_snapshot(original),
                "email": original.email,
                "first_name": original.first_name,
                "last_name": original.last_name,
            }
            if original.is_superuser and not obj.is_superuser and User.objects.filter(is_superuser=True).count() <= 1:
                raise ValidationError("Не можна забрати права останнього суперкористувача.")
        super().save_model(request, obj, form, change)
        if not change:
            _write_audit(
                request.user,
                obj,
                AdminAuditLog.Action.USER_CREATED,
                "Створено через Django Admin.",
                {"role": get_admin_role(obj)},
            )
        else:
            before = obj._admin_audit_before
            previous = {field: before[field] for field in ("email", "first_name", "last_name")}
            current = {field: getattr(obj, field) for field in previous}
            changed = [field for field in previous if previous[field] != current[field]]
            if changed:
                _write_audit(request.user, obj, AdminAuditLog.Action.USER_UPDATED, "Оновлено через Django Admin.", {
                    "before": previous,
                    "after": current,
                    "changed_fields": changed,
                })

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if not change:
            return
        user = form.instance
        before = getattr(user, "_admin_audit_before", None)
        if not before:
            return
        after = _role_snapshot(user)
        if before["role"] == after:
            return
        if user.pk == request.user.pk:
            raise ValidationError("Не можна змінювати власну адміністративну роль.")
        if not request.user.is_superuser:
            raise ValidationError("Змінювати адміністративні права може лише суперкористувач.")
        if before["role"]["role"] == "superuser" and after["role"] != "superuser" and User.objects.filter(is_superuser=True).count() <= 1:
            raise ValidationError("Не можна забрати права останнього суперкористувача.")
        _write_audit(request.user, user, AdminAuditLog.Action.USER_ROLE_CHANGED, "Зміна через Django Admin.", {
            "before": before["role"],
            "after": after,
        })


if admin.site.is_registered(Group):
    admin.site.unregister(Group)


@admin.register(Group)
class StudyMeGroupAdmin(GroupAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def save_model(self, request, obj, form, change):
        if change:
            obj._audit_before_permissions = set(obj.permissions.values_list("id", flat=True))
        else:
            obj._audit_before_permissions = set()
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if not change:
            return
        group = form.instance
        before = getattr(group, "_audit_before_permissions", set())
        after = set(group.permissions.values_list("id", flat=True))
        if before == after:
            return
        self._audit_group_members(
            request.user,
            group,
            set(User.objects.filter(groups=group).values_list("id", flat=True)),
            {"permissions_before": sorted(before), "permissions_after": sorted(after)},
            "Зміна permissions групи через Django Admin.",
        )

    def delete_model(self, request, obj):
        members = set(User.objects.filter(groups=obj).values_list("id", flat=True))
        self._audit_group_members(
            request.user,
            obj,
            members,
            {"permissions_before": sorted(obj.permissions.values_list("id", flat=True)), "permissions_after": []},
            "Видалення групи через Django Admin.",
        )
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        groups = list(queryset)
        for group in groups:
            members = set(User.objects.filter(groups=group).values_list("id", flat=True))
            self._audit_group_members(
                request.user,
                group,
                members,
                {"permissions_before": sorted(group.permissions.values_list("id", flat=True)), "permissions_after": []},
                "Видалення групи через Django Admin.",
            )
        queryset.delete()

    @staticmethod
    def _audit_group_members(actor, group, member_ids, details, reason):
        for user in User.objects.filter(pk__in=member_ids):
            _write_audit(
                actor,
                user,
                AdminAuditLog.Action.USER_ROLE_CHANGED,
                reason,
                {"group_id": group.pk, "group_name": group.name, **details},
            )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "timezone", "max_daily_minutes", "max_session_minutes", "updated_at")
    list_filter = ("timezone",)
    search_fields = ("user__email", "user__first_name", "user__last_name")
    autocomplete_fields = ("user",)
    readonly_fields = ("created_at", "updated_at")


admin.site.site_header = "StudyMe — адміністрування"
admin.site.site_title = "StudyMe Admin"
admin.site.index_title = "Керування даними StudyMe"
