from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone as django_timezone

from apps.accounts.models import UserProfile
from apps.common.models import OwnedModel, TimezoneAwareFieldsMixin
from apps.tasks.models import Task


class StudyPlan(TimezoneAwareFieldsMixin, OwnedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Чернетка"
        ACTIVE = "active", "Активний"
        COMPLETED = "completed", "Завершений"
        ARCHIVED = "archived", "Архівований"

    class OptimizerStatus(models.TextChoices):
        NOT_RUN = "not_run", "Не запускався"
        QUEUED = "queued", "У черзі"
        RUNNING = "running", "Виконується"
        SUCCEEDED = "succeeded", "Успішно"
        INFEASIBLE = "infeasible", "Немає допустимого розв’язку"
        FAILED = "failed", "Помилка"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="study_plans",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    optimizer_status = models.CharField(
        max_length=12,
        choices=OptimizerStatus.choices,
        default=OptimizerStatus.NOT_RUN,
    )
    objective_value = models.DecimalField(max_digits=16, decimal_places=6, null=True, blank=True)
    optimization_settings = models.JSONField(default=dict, blank=True)
    calculation_summary = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.CheckConstraint(
                condition=Q(start_date__lte=F("end_date")),
                name="plan_start_on_or_before_end",
            ),
            models.CheckConstraint(
                condition=Q(status__in=("draft", "active", "completed", "archived")),
                name="plan_status_valid",
            ),
            models.CheckConstraint(
                condition=Q(optimizer_status__in=("not_run", "queued", "running", "succeeded", "infeasible", "failed")),
                name="plan_optimizer_status_valid",
            ),
            models.UniqueConstraint(
                fields=("user",),
                condition=Q(status="active"),
                name="plans_one_active_per_user",
            ),
        ]
        indexes = [
            models.Index(fields=("user", "status", "start_date", "end_date"), name="plan_user_status_dates_idx"),
        ]

    timezone_aware_fields = ("activated_at",)

    def clean(self):
        super().clean()
        errors = {}
        if self.start_date and self.end_date and self.start_date > self.end_date:
            errors["end_date"] = "Кінець періоду не може бути раніше за його початок."
        if self.activated_at and not django_timezone.is_aware(self.activated_at):
            errors["activated_at"] = "Дата активації має містити часовий пояс."

        if self.pk and self.user_id:
            previous_owner_id = type(self).objects.filter(pk=self.pk).values_list("user_id", flat=True).first()
            if previous_owner_id and previous_owner_id != self.user_id and self.sessions.exists():
                errors["user"] = "Не можна змінити власника плану, що має навчальні сесії."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.status == self.Status.ACTIVE and self.activated_at is None:
            self.activated_at = django_timezone.now()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"План {self.start_date} — {self.end_date} ({self.get_status_display()})"


class StudySession(TimezoneAwareFieldsMixin, OwnedModel):
    class Status(models.TextChoices):
        PLANNED = "planned", "Запланована"
        IN_PROGRESS = "in_progress", "У процесі"
        COMPLETED = "completed", "Завершена"
        CANCELLED = "cancelled", "Скасована"

    class Source(models.TextChoices):
        MANUAL = "manual", "Створена вручну"
        OPTIMIZER = "optimizer", "Створена оптимізатором"

    ACTIVE_STATUSES = (Status.PLANNED, Status.IN_PROGRESS)

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="study_sessions",
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.PROTECT,
        related_name="study_sessions",
    )
    plan = models.ForeignKey(
        StudyPlan,
        on_delete=models.SET_NULL,
        related_name="sessions",
        null=True,
        blank=True,
    )
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    actual_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED)
    source = models.CharField(max_length=12, choices=Source.choices, default=Source.MANUAL)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("start_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")),
                name="session_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(actual_duration_minutes__isnull=True) | Q(actual_duration_minutes__gt=0),
                name="session_actual_minutes_positive",
            ),
            models.CheckConstraint(
                condition=Q(status__in=("planned", "in_progress", "completed", "cancelled")),
                name="session_status_valid",
            ),
            models.CheckConstraint(
                condition=Q(source__in=("manual", "optimizer")),
                name="session_source_valid",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="completed")
                    | Q(actual_duration_minutes__isnull=False, actual_duration_minutes__gt=0)
                ),
                name="session_completed_actual_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("user", "start_at"), name="session_user_start_idx"),
            models.Index(fields=("user", "status", "start_at"), name="session_user_status_start_idx"),
            models.Index(fields=("task", "status"), name="session_task_status_idx"),
            models.Index(fields=("plan", "start_at"), name="session_plan_start_idx"),
        ]

    timezone_aware_fields = ("start_at", "end_at")

    def clean(self):
        super().clean()
        errors = {}
        if self.start_at and not django_timezone.is_aware(self.start_at):
            errors["start_at"] = "Час початку має містити часовий пояс."
        if self.end_at and not django_timezone.is_aware(self.end_at):
            errors["end_at"] = "Час завершення має містити часовий пояс."
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            errors["end_at"] = "Час завершення має бути пізніше за час початку."
        if self.status == self.Status.COMPLETED and not self.actual_duration_minutes:
            errors["actual_duration_minutes"] = "Для завершеної сесії вкажіть фактичну тривалість у хвилинах."
        if self.actual_duration_minutes == 0:
            errors["actual_duration_minutes"] = "Фактична тривалість має бути більшою за нуль."

        if self.user_id and self.task_id:
            task_owner_id = Task.objects.filter(pk=self.task_id).values_list("user_id", flat=True).first()
            if task_owner_id and task_owner_id != self.user_id:
                errors["task"] = "Завдання та навчальна сесія повинні належати одному користувачу."

        plan = None
        if self.plan_id:
            plan = StudyPlan.objects.filter(pk=self.plan_id).values("user_id", "start_date", "end_date").first()
            if plan and self.user_id and plan["user_id"] != self.user_id:
                errors["plan"] = "Навчальний план і сесія повинні належати одному користувачу."

            if plan and self.start_at and self.end_at and django_timezone.is_aware(self.start_at) and django_timezone.is_aware(self.end_at):
                timezone_name = (
                    UserProfile.objects.filter(user_id=self.user_id).values_list("timezone", flat=True).first()
                    or settings.TIME_ZONE
                )
                try:
                    user_timezone = ZoneInfo(timezone_name)
                except (ZoneInfoNotFoundError, ValueError):
                    user_timezone = ZoneInfo(settings.TIME_ZONE)
                local_start = self.start_at.astimezone(user_timezone).date()
                local_end = self.end_at.astimezone(user_timezone).date()
                if local_start < plan["start_date"] or local_end > plan["end_date"]:
                    errors["plan"] = "Час навчальної сесії має вкладатися в період плану користувача."

        if self.pk and self.user_id:
            previous = type(self).objects.filter(pk=self.pk).values("user_id", "task_id", "status").first()
            if previous:
                if previous["user_id"] != self.user_id:
                    errors["user"] = "Власника навчальної сесії змінювати не можна."
                if previous["status"] == self.Status.COMPLETED and previous["task_id"] != self.task_id:
                    errors["task"] = "Не можна переприв’язати завершену сесію до іншого завдання."

        if (
            self.user_id
            and self.status in self.ACTIVE_STATUSES
            and self.start_at
            and self.end_at
            and django_timezone.is_aware(self.start_at)
            and django_timezone.is_aware(self.end_at)
        ):
            overlaps = type(self).objects.filter(
                user_id=self.user_id,
                status__in=self.ACTIVE_STATUSES,
                start_at__lt=self.end_at,
                end_at__gt=self.start_at,
            )
            # Draft optimizer proposals are not part of the active calendar and
            # may overlap replaceable sessions from the current active plan.
            # They still may not conflict with manually fixed study time.
            is_draft_optimizer_session = (
                self.source == self.Source.OPTIMIZER
                and self.plan_id
                and StudyPlan.objects.filter(pk=self.plan_id, status=StudyPlan.Status.DRAFT).exists()
            )
            if is_draft_optimizer_session:
                overlaps = overlaps.filter(source=self.Source.MANUAL)
            else:
                overlaps = overlaps.filter(
                    Q(source=self.Source.MANUAL)
                    | Q(source=self.Source.OPTIMIZER, plan__status=StudyPlan.Status.ACTIVE)
                    | Q(source=self.Source.OPTIMIZER, plan__isnull=True)
                )
            if self.pk:
                overlaps = overlaps.exclude(pk=self.pk)
            if overlaps.exists():
                errors["start_at"] = "Активні навчальні сесії одного користувача не можуть перетинатися."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.task.title}: {self.start_at:%Y-%m-%d %H:%M}"


def active_calendar_sessions(user):
    """Return non-cancelled unplanned manual sessions and sessions from active plans.

    Draft/archived optimizer proposals are intentionally excluded until a plan
    is activated, so draft creation never changes the calendar shown to users.
    """
    return StudySession.objects.filter(user=user).exclude(status=StudySession.Status.CANCELLED).filter(
        Q(source=StudySession.Source.MANUAL, plan__isnull=True) | Q(plan__status=StudyPlan.Status.ACTIVE)
    )
