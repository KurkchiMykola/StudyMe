from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q, Sum, Value
from django.db.models.lookups import Exact
from django.db.models.functions import Mod
from django.utils import timezone as django_timezone

from apps.common.models import OwnedModel, TimezoneAwareFieldsMixin
from apps.subjects.models import Subject


class Task(TimezoneAwareFieldsMixin, OwnedModel):
    class Status(models.TextChoices):
        NEW = "new", "Нове"
        IN_PROGRESS = "in_progress", "У процесі"
        COMPLETED = "completed", "Виконане"
        ARCHIVED = "archived", "Архівоване"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="tasks",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.PROTECT,
        related_name="tasks",
    )
    title = models.CharField(max_length=240)
    description = models.TextField(blank=True, max_length=10000)
    estimated_remaining_minutes = models.PositiveIntegerField(default=60)
    priority = models.PositiveSmallIntegerField(default=3)
    deadline = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("deadline", "-priority", "id")
        constraints = [
            models.CheckConstraint(
                condition=Q(priority__gte=1, priority__lte=5),
                name="tasks_priority_1_to_5",
            ),
            models.CheckConstraint(
                condition=Q(estimated_remaining_minutes__gt=0),
                name="tasks_remaining_minutes_positive",
            ),
            models.CheckConstraint(
                condition=Exact(Mod(F("estimated_remaining_minutes"), Value(30)), Value(0)),
                name="tasks_remaining_minutes_multiple_30",
            ),
            models.CheckConstraint(
                condition=Q(status__in=("new", "in_progress", "completed", "archived")),
                name="tasks_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=("user", "status", "deadline"), name="tasks_user_status_due_idx"),
            models.Index(fields=("subject", "status"), name="tasks_subject_status_idx"),
        ]

    timezone_aware_fields = ("deadline",)

    def clean(self):
        super().clean()
        errors = {}
        if not self.title or not self.title.strip():
            errors["title"] = "Назва завдання обов’язкова."
        if self.estimated_remaining_minutes <= 0 or self.estimated_remaining_minutes % 30 != 0:
            errors["estimated_remaining_minutes"] = "Тривалість має бути додатною та кратною 30 хвилинам."
        if self.user_id and self.subject_id:
            subject_owner_id = Subject.objects.filter(pk=self.subject_id).values_list("user_id", flat=True).first()
            if subject_owner_id and subject_owner_id != self.user_id:
                errors["subject"] = "Предмет і завдання повинні належати одному користувачу."

        if self.deadline and not django_timezone.is_aware(self.deadline):
            errors["deadline"] = "Дедлайн має містити часовий пояс."

        if self.pk and self.user_id:
            previous_owner_id = type(self).objects.filter(pk=self.pk).values_list("user_id", flat=True).first()
            if previous_owner_id and previous_owner_id != self.user_id and self.study_sessions.exists():
                errors["user"] = "Не можна змінити власника завдання, що має навчальні сесії."

        if errors:
            raise ValidationError(errors)

    @property
    def actual_minutes_spent(self):
        """Derived from completed sessions; never stored alongside the estimate."""
        if not self.pk:
            return 0
        total = self.study_sessions.filter(status="completed").aggregate(total=Sum("actual_duration_minutes"))["total"]
        return total or 0

    @property
    def is_overdue(self):
        return bool(
            self.deadline
            and self.deadline < django_timezone.now()
            and self.status not in (self.Status.COMPLETED, self.Status.ARCHIVED)
        )

    def __str__(self):
        return self.title
