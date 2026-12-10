from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.common.models import OwnedModel


class AvailabilityRule(OwnedModel):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Понеділок"
        TUESDAY = 1, "Вівторок"
        WEDNESDAY = 2, "Середа"
        THURSDAY = 3, "Четвер"
        FRIDAY = 4, "П’ятниця"
        SATURDAY = 5, "Субота"
        SUNDAY = 6, "Неділя"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="availability_rules",
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("weekday", "start_time", "id")
        constraints = [
            models.CheckConstraint(
                condition=Q(weekday__gte=0, weekday__lte=6),
                name="availability_rule_weekday_0_to_6",
            ),
            models.CheckConstraint(
                condition=Q(start_time__lt=F("end_time")),
                name="availability_rule_start_before_end",
            ),
            models.UniqueConstraint(
                fields=("user", "weekday", "start_time"),
                name="avail_rule_owner_day_start",
            ),
        ]
        indexes = [
            models.Index(fields=("user", "weekday", "is_active"), name="avail_rule_user_day_active_idx"),
        ]

    def clean(self):
        super().clean()
        if self.start_time is not None and self.end_time is not None and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "Кінець доступного часу має бути пізніше за початок."})
        for field_name in ("start_time", "end_time"):
            value = getattr(self, field_name)
            if value is not None and (value.second or value.microsecond):
                raise ValidationError({field_name: "Час задається з точністю до хвилини."})

        if self.user_id and self.is_active and self.start_time is not None and self.end_time is not None:
            overlaps = type(self).objects.filter(
                user_id=self.user_id,
                weekday=self.weekday,
                is_active=True,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time,
            )
            if self.pk:
                overlaps = overlaps.exclude(pk=self.pk)
            if overlaps.exists():
                raise ValidationError({"start_time": "Активні правила одного дня не можуть перетинатися."})

    def __str__(self):
        return f"{self.get_weekday_display()} {self.start_time:%H:%M}–{self.end_time:%H:%M}"


class AvailabilityException(OwnedModel):
    class Type(models.TextChoices):
        REPLACE = "replace", "Замінити графік на цю дату"
        ADD = "add", "Додати доступний час"
        BLOCK = "block", "Заблокувати час"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="availability_exceptions",
    )
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    type = models.CharField(max_length=8, choices=Type.choices)
    description = models.CharField(max_length=240, blank=True)
    is_all_day = models.BooleanField(default=False)

    class Meta:
        ordering = ("date", "start_time", "id")
        constraints = [
            models.CheckConstraint(
                condition=Q(start_time__lt=F("end_time")),
                name="availability_exception_start_before_end",
            ),
            models.CheckConstraint(
                condition=Q(type__in=("replace", "add", "block")),
                name="avail_exception_type_valid",
            ),
            models.CheckConstraint(
                condition=Q(is_all_day=False) | Q(type="block"),
                name="avail_exception_all_day_block_only",
            ),
        ]
        indexes = [
            models.Index(fields=("user", "date"), name="avail_exception_user_date_idx"),
        ]

    def clean(self):
        super().clean()
        if self.is_all_day:
            if self.type != self.Type.BLOCK:
                raise ValidationError({"is_all_day": "Повна недоступність має бути винятком типу block."})
            # TimeField cannot represent 24:00. The service treats this canonical
            # range as [local midnight, next local midnight) when is_all_day is set.
            from datetime import time

            self.start_time = time.min
            self.end_time = time.max
        if self.start_time is not None and self.end_time is not None and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "Кінець винятку має бути пізніше за початок."})
        if not self.is_all_day:
            for field_name in ("start_time", "end_time"):
                value = getattr(self, field_name)
                if value is not None and (value.second or value.microsecond):
                    raise ValidationError({field_name: "Час задається з точністю до хвилини."})

        if self.user_id and self.date and self.start_time is not None and self.end_time is not None:
            overlaps = type(self).objects.filter(
                user_id=self.user_id,
                date=self.date,
                type=self.type,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time,
            )
            if self.pk:
                overlaps = overlaps.exclude(pk=self.pk)
            if overlaps.exists():
                raise ValidationError({"start_time": "Винятки одного типу на дату не можуть перетинатися."})

    def __str__(self):
        return f"{self.date} {self.start_time:%H:%M}–{self.end_time:%H:%M} ({self.type})"
