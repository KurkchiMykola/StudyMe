from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class AdminAuditLog(models.Model):
    class Action(models.TextChoices):
        USER_CREATED = "USER_CREATED", "Створення користувача"
        USER_BLOCKED = "USER_BLOCKED", "Блокування користувача"
        USER_UNBLOCKED = "USER_UNBLOCKED", "Розблокування користувача"
        USER_UPDATED = "USER_UPDATED", "Оновлення користувача"
        USER_DELETED = "USER_DELETED", "Видалення користувача"
        USER_ROLE_CHANGED = "USER_ROLE_CHANGED", "Зміна ролі"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="admin_audit_entries",
    )
    actor_snapshot_id = models.PositiveBigIntegerField(null=True, blank=True)
    actor_email_snapshot = models.EmailField(blank=True)
    target_user_id = models.PositiveBigIntegerField()
    target_email = models.EmailField()
    action = models.CharField(max_length=24, choices=Action.choices)
    reason = models.TextField(blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(fields=("-created_at", "action"), name="audit_created_action_idx"),
            models.Index(fields=("target_email", "created_at"), name="audit_target_email_date_idx"),
            models.Index(fields=("actor_snapshot_id", "created_at"), name="audit_actor_date_idx"),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Записи адміністративного журналу не можна змінювати.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Записи адміністративного журналу не можна видаляти.")

    def __str__(self):
        return f"{self.action}: {self.target_email} ({self.created_at:%Y-%m-%d %H:%M})"
