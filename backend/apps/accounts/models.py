from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Value
from django.db.models.functions import Lower
from django.db.models.lookups import Exact

from apps.accounts.managers import UserManager
from apps.common.models import ValidatedModel


class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    # Incremented when credentials are forcibly revoked by an administrator.
    auth_version = models.PositiveIntegerField(default=0, editable=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        permissions = [
            ("view_admin_dashboard", "Can view the administrative dashboard"),
            ("view_users", "Can view user accounts"),
            ("manage_users", "Can edit user accounts"),
            ("block_users", "Can block and unblock user accounts"),
            ("delete_users", "Can permanently delete user accounts"),
            ("view_audit_logs", "Can view administrative audit logs"),
            ("manage_admin_roles", "Can manage administrative roles"),
        ]
        constraints = [
            models.UniqueConstraint(Lower("email"), name="accounts_user_email_ci_unique"),
        ]

    def __str__(self):
        return self.email


class UserProfile(ValidatedModel):
    user = models.OneToOneField(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="profile",
    )
    timezone = models.CharField(max_length=64, default="Europe/Kyiv")
    max_daily_minutes = models.PositiveSmallIntegerField(default=240)
    max_session_minutes = models.PositiveSmallIntegerField(default=90)
    default_priority_weight = models.DecimalField(max_digits=4, decimal_places=3, default=Decimal("0.600"))
    default_urgency_weight = models.DecimalField(max_digits=4, decimal_places=3, default=Decimal("0.400"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("user_id",)
        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_daily_minutes__gt=0, max_daily_minutes__lte=1440),
                name="profile_daily_minutes_range",
            ),
            models.CheckConstraint(
                condition=models.Q(max_session_minutes__gt=0, max_session_minutes__lte=1440),
                name="profile_session_minutes_range",
            ),
            models.CheckConstraint(
                condition=models.Q(max_session_minutes__lte=models.F("max_daily_minutes")),
                name="profile_session_lte_daily",
            ),
            models.CheckConstraint(
                condition=models.Q(default_priority_weight__gte=0, default_priority_weight__lte=1),
                name="profile_priority_weight_range",
            ),
            models.CheckConstraint(
                condition=models.Q(default_urgency_weight__gte=0, default_urgency_weight__lte=1),
                name="profile_urgency_weight_range",
            ),
            models.CheckConstraint(
                condition=Exact(
                    F("default_priority_weight") + F("default_urgency_weight"),
                    Value(Decimal("1.000")),
                ),
                name="profile_default_weights_sum_one",
            ),
        ]

    def clean(self):
        super().clean()
        if self.default_priority_weight + self.default_urgency_weight != Decimal("1.000"):
            raise ValidationError({"default_urgency_weight": "Сума ваг пріоритету й терміновості має дорівнювати 1."})
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            raise ValidationError({"timezone": "Вкажіть коректний IANA часовий пояс."})

    def __str__(self):
        return f"Профіль {self.user.email}"
