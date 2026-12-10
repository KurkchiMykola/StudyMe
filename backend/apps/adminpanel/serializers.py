from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.adminpanel.permissions import ADMIN_PERMISSION_CODENAMES
from apps.adminpanel.models import AdminAuditLog

User = get_user_model()


def get_admin_role(user):
    if user.is_superuser:
        return "superuser"
    if user.is_staff:
        return "admin"
    return "user"


def get_admin_permission_codenames(user):
    available = {f"accounts.{code}" for code in ADMIN_PERMISSION_CODENAMES}
    return sorted(available if user.is_superuser else user.get_all_permissions().intersection(available))


class AdminAccessSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="pk")
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    role = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    def get_role(self, user):
        return get_admin_role(user)

    def get_permissions(self, user):
        return [permission.split(".", 1)[1] for permission in get_admin_permission_codenames(user)]


class AdminUserListSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "date_joined", "last_login", "is_active", "role")

    def get_role(self, user):
        return get_admin_role(user)


class AdminUserDetailSerializer(AdminUserListSerializer):
    permissions = serializers.SerializerMethodField()

    class Meta(AdminUserListSerializer.Meta):
        fields = AdminUserListSerializer.Meta.fields + ("is_staff", "is_superuser", "permissions")

    def get_permissions(self, user):
        return [permission.split(".", 1)[1] for permission in get_admin_permission_codenames(user)]


class AdminUserUpdateSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    reason = serializers.CharField(max_length=1000, required=False, allow_blank=True)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Користувач із цією електронною поштою вже існує.")
        return value

    def validate(self, attrs):
        if not set(attrs).intersection({"email", "first_name", "last_name"}):
            raise serializers.ValidationError("Вкажіть принаймні одне поле для зміни.")
        return attrs


class AdminBlockSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=1000, allow_blank=False, trim_whitespace=True)


class AdminUnblockSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=1000, required=False, allow_blank=True)


class AdminDeleteSerializer(serializers.Serializer):
    confirmation_email = serializers.EmailField()
    reason = serializers.CharField(max_length=1000, allow_blank=False, trim_whitespace=True)


class AdminRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=("user", "admin", "superuser"))
    permissions = serializers.ListField(
        child=serializers.ChoiceField(choices=ADMIN_PERMISSION_CODENAMES),
        required=False,
        allow_empty=True,
        max_length=len(ADMIN_PERMISSION_CODENAMES),
    )
    reason = serializers.CharField(max_length=1000, allow_blank=False, trim_whitespace=True)

    def validate(self, attrs):
        if attrs["role"] != "admin" and attrs.get("permissions"):
            raise serializers.ValidationError({"permissions": "Окремі permissions можна призначати лише ролі адміністратора."})
        if len(set(attrs.get("permissions", []))) != len(attrs.get("permissions", [])):
            raise serializers.ValidationError({"permissions": "Список permissions не повинен містити повторів."})
        return attrs


class AdminUserListQuerySerializer(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True, max_length=160)
    status = serializers.ChoiceField(choices=("all", "active", "blocked"), required=False, default="all")
    role = serializers.ChoiceField(choices=("all", "user", "admin", "superuser"), required=False, default="all")
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    ordering = serializers.ChoiceField(
        choices=("date_joined", "-date_joined", "last_login", "-last_login", "email", "-email", "first_name", "-first_name"),
        required=False,
        default="-date_joined",
    )

    def validate(self, attrs):
        if attrs.get("date_from") and attrs.get("date_to") and attrs["date_from"] > attrs["date_to"]:
            raise serializers.ValidationError({"date_to": "Кінцева дата має бути не раніше початкової."})
        return attrs


class AdminPeriodSerializer(serializers.Serializer):
    days = serializers.ChoiceField(choices=(7, 30, 90), required=False, default=30)


class AdminAuditQuerySerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=AdminAuditLog.Action.choices, required=False)
    actor_id = serializers.IntegerField(min_value=1, required=False)
    target_user_id = serializers.IntegerField(min_value=1, required=False)
    search = serializers.CharField(required=False, allow_blank=True, max_length=160)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    def validate(self, attrs):
        if attrs.get("date_from") and attrs.get("date_to") and attrs["date_from"] > attrs["date_to"]:
            raise serializers.ValidationError({"date_to": "Кінцева дата має бути не раніше початкової."})
        return attrs


class AdminAuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AdminAuditLog
        fields = (
            "id",
            "actor_snapshot_id",
            "actor_email_snapshot",
            "actor_name",
            "target_user_id",
            "target_email",
            "action",
            "reason",
            "details",
            "created_at",
        )

    def get_actor_name(self, entry):
        if entry.actor:
            return f"{entry.actor.first_name} {entry.actor.last_name}".strip() or entry.actor.email
        return entry.actor_email_snapshot


class AdminDashboardAuditSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AdminAuditLog
        fields = (
            "id",
            "actor_snapshot_id",
            "actor_email_snapshot",
            "actor_name",
            "target_user_id",
            "target_email",
            "action",
            "reason",
            "created_at",
        )

    def get_actor_name(self, entry):
        if entry.actor:
            return f"{entry.actor.first_name} {entry.actor.last_name}".strip() or entry.actor.email
        return entry.actor_email_snapshot


class AdminUserActivitySerializer(serializers.Serializer):
    subject_count = serializers.IntegerField()
    task_count = serializers.IntegerField()
    completed_task_count = serializers.IntegerField()
    plan_count = serializers.IntegerField()
    session_count = serializers.IntegerField()
    actual_study_minutes = serializers.IntegerField()
