from datetime import datetime

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from apps.subjects.models import Subject
from apps.tasks.models import Task


class TimezoneAwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        if isinstance(value, str):
            parsed = parse_datetime(value)
            if parsed and parsed.utcoffset() is None:
                raise ValidationError("Дедлайн має містити часовий пояс, наприклад Z або +03:00.")
        elif isinstance(value, datetime) and value.utcoffset() is None:
            raise ValidationError("Дедлайн має містити часовий пояс.")
        return super().to_internal_value(value)


class TaskSerializer(serializers.ModelSerializer):
    subject = serializers.PrimaryKeyRelatedField(queryset=Subject.objects.none())
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    actual_minutes_spent = serializers.SerializerMethodField()
    study_session_count = serializers.SerializerMethodField()
    deadline = TimezoneAwareDateTimeField(allow_null=True, required=False)

    class Meta:
        model = Task
        fields = (
            "id",
            "subject",
            "subject_name",
            "title",
            "description",
            "estimated_remaining_minutes",
            "actual_minutes_spent",
            "priority",
            "deadline",
            "status",
            "is_overdue",
            "study_session_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "actual_minutes_spent", "is_overdue", "study_session_count", "created_at", "updated_at")
        extra_kwargs = {
            "title": {"required": True, "allow_blank": False, "trim_whitespace": True},
            "estimated_remaining_minutes": {"required": False, "min_value": 1},
            "priority": {"required": False, "min_value": 1, "max_value": 5},
            "status": {"required": False},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["subject"].queryset = Subject.objects.filter(user=request.user)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Назва завдання обов’язкова.")
        return value

    def validate_estimated_remaining_minutes(self, value):
        if value <= 0 or value % 30 != 0:
            raise serializers.ValidationError("Тривалість має бути додатною та кратною 30 хвилинам.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        subject = attrs.get("subject", getattr(self.instance, "subject", None))
        if subject and subject.user_id != user.id:
            raise serializers.ValidationError({"subject": "Виберіть власний предмет."})
        return attrs

    def get_actual_minutes_spent(self, obj):
        value = getattr(obj, "session_actual_minutes_total", None)
        return value if value is not None else obj.actual_minutes_spent

    def get_study_session_count(self, obj):
        value = getattr(obj, "study_session_count", None)
        return value if value is not None else obj.study_sessions.count()

    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc


class TaskStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Task.Status.choices)
