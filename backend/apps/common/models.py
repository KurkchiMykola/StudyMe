from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models, router, transaction
from django.utils.dateparse import parse_datetime
from django.utils import timezone


class TimezoneAwareFieldsMixin:
    timezone_aware_fields = ()

    def clean_fields(self, exclude=None):
        excluded = set(exclude or ())
        errors = {}
        for field_name in self.timezone_aware_fields:
            if field_name in excluded:
                continue
            value = self.__dict__.get(field_name)
            if isinstance(value, str):
                value = parse_datetime(value) or value
            if isinstance(value, datetime) and not timezone.is_aware(value):
                errors[field_name] = "Дата й час мають містити часовий пояс."
        if errors:
            raise ValidationError(errors)
        return super().clean_fields(exclude=exclude)


class ValidatedModel(models.Model):
    """Run model validation on ordinary saves; DB constraints remain authoritative."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class OwnedModel(ValidatedModel):
    """Serialize owner-scoped validation and writes on the owner row."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        owner_id = getattr(self, "user_id", None)
        if owner_id is None:
            return super().save(*args, **kwargs)

        using = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        user_model = get_user_model()
        with transaction.atomic(using=using):
            user_model._base_manager.using(using).select_for_update().get(pk=owner_id)
            self.full_clean()
            return super(ValidatedModel, self).save(*args, **kwargs)
