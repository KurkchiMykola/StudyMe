from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.subjects.models import Subject
from apps.tasks.models import Task


class SubjectSerializer(serializers.ModelSerializer):
    task_count = serializers.SerializerMethodField()
    active_task_count = serializers.SerializerMethodField()
    completed_task_count = serializers.SerializerMethodField()
    progress_percent = serializers.SerializerMethodField()

    class Meta:
        model = Subject
        fields = (
            "id",
            "name",
            "teacher",
            "description",
            "color",
            "created_at",
            "updated_at",
            "task_count",
            "active_task_count",
            "completed_task_count",
            "progress_percent",
        )
        read_only_fields = ("id", "created_at", "updated_at", "task_count", "active_task_count", "completed_task_count", "progress_percent")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Назва предмета обов’язкова.")
        user = self.context["request"].user
        duplicates = Subject.objects.filter(user=user, name__iexact=value)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("Предмет із такою назвою вже існує.")
        return value

    def get_progress_percent(self, obj):
        total = self.get_active_task_count(obj)
        completed = self.get_completed_task_count(obj)
        return round(completed * 100 / total) if total else 0

    def get_task_count(self, obj):
        value = getattr(obj, "task_count", None)
        return value if value is not None else obj.tasks.count()

    def get_active_task_count(self, obj):
        value = getattr(obj, "active_task_count", None)
        return value if value is not None else obj.tasks.exclude(status=Task.Status.ARCHIVED).count()

    def get_completed_task_count(self, obj):
        value = getattr(obj, "completed_task_count", None)
        return value if value is not None else obj.tasks.filter(status=Task.Status.COMPLETED).count()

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
