from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.conf import settings

from apps.common.models import OwnedModel


class Subject(OwnedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="subjects",
    )
    name = models.CharField(max_length=160)
    teacher = models.CharField(max_length=160, blank=True)
    description = models.TextField(blank=True, max_length=5000)
    color = models.CharField(
        max_length=7,
        default="#3659A2",
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Вкажіть HEX-колір у форматі #RRGGBB.")],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name", "id")
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                "user",
                name="subjects_owner_name_ci_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=("user", "created_at"), name="subjects_user_created_idx"),
        ]

    def clean(self):
        super().clean()
        if self.pk and self.user_id:
            previous_owner_id = type(self).objects.filter(pk=self.pk).values_list("user_id", flat=True).first()
            if previous_owner_id and previous_owner_id != self.user_id and self.tasks.exists():
                raise ValidationError({"user": "Не можна змінити власника предмета, що має завдання."})

    def __str__(self):
        return self.name
