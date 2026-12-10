from datetime import timedelta, timezone as datetime_timezone
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from apps.accounts.models import UserProfile
from apps.planning.models import StudyPlan, StudySession
from apps.planning.session_services import create_manual_session, update_study_session
from apps.tasks.models import Task


class OptimizationSettingsSerializer(serializers.Serializer):
    alpha = serializers.FloatField(required=False, min_value=0, max_value=1)
    beta = serializers.FloatField(required=False, min_value=0, max_value=1)
    time_limit_seconds = serializers.FloatField(required=False, default=10.0, min_value=1, max_value=60)
    max_daily_minutes = serializers.IntegerField(required=False, min_value=1, max_value=1440)
    max_session_minutes = serializers.IntegerField(required=False, min_value=1, max_value=1440)

    def validate(self, attrs):
        alpha, beta = attrs.get("alpha"), attrs.get("beta")
        if alpha is not None and beta is not None and abs(alpha + beta - 1.0) > 1e-9:
            raise serializers.ValidationError("Сума alpha та beta має дорівнювати 1.")
        return {
            **({"alpha": alpha} if alpha is not None else {}),
            **({"beta": beta} if beta is not None else {}),
            "time_limit_seconds": attrs.get("time_limit_seconds", 10.0),
            **({"max_daily_minutes": attrs["max_daily_minutes"]} if "max_daily_minutes" in attrs else {}),
            **({"max_session_minutes": attrs["max_session_minutes"]} if "max_session_minutes" in attrs else {}),
        }


class PlanOptimizationRequestSerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    optimization_settings = OptimizationSettingsSerializer(required=False, default=dict)

    def validate(self, attrs):
        user = self.context["request"].user
        profile = getattr(user, "profile", None)
        timezone_name = getattr(profile, "timezone", "Europe/Kyiv")
        local_today = timezone.localdate(timezone=ZoneInfo(timezone_name))
        start_date = attrs.get("start_date", local_today)
        end_date = attrs.get("end_date", start_date + timedelta(days=13))
        if start_date < local_today:
            raise serializers.ValidationError({"start_date": "Початок періоду не може бути в минулому."})
        if end_date < start_date:
            raise serializers.ValidationError({"end_date": "Кінець періоду має бути не раніше початку."})
        if (end_date - start_date).days >= 90:
            raise serializers.ValidationError({"end_date": "Період планування може тривати не більше 90 днів."})
        attrs["start_date"] = start_date
        attrs["end_date"] = end_date
        profile = profile or UserProfile.objects.filter(user=user).first()
        attrs["optimization_settings"] = {
            "alpha": float(profile.default_priority_weight) if profile else 0.6,
            "beta": float(profile.default_urgency_weight) if profile else 0.4,
            "time_limit_seconds": 10.0,
            "max_daily_minutes": profile.max_daily_minutes if profile else 240,
            "max_session_minutes": profile.max_session_minutes if profile else 90,
            **attrs.get("optimization_settings", {}),
        }
        if abs(attrs["optimization_settings"]["alpha"] + attrs["optimization_settings"]["beta"] - 1.0) > 1e-9:
            raise serializers.ValidationError({"optimization_settings": "Сума alpha та beta має дорівнювати 1."})
        if attrs["optimization_settings"]["max_session_minutes"] > attrs["optimization_settings"]["max_daily_minutes"]:
            raise serializers.ValidationError({"optimization_settings": "Максимальна тривалість сесії не може перевищувати денний ліміт."})
        return attrs


class StudySessionPlanSerializer(serializers.ModelSerializer):
    task_id = serializers.IntegerField(read_only=True)
    task_title = serializers.CharField(source="task.title", read_only=True)
    duration_minutes = serializers.SerializerMethodField()

    class Meta:
        model = StudySession
        fields = (
            "id",
            "task_id",
            "task_title",
            "plan_id",
            "start_at",
            "end_at",
            "duration_minutes",
            "actual_duration_minutes",
            "status",
            "source",
            "notes",
        )
        read_only_fields = fields

    def get_duration_minutes(self, obj):
        elapsed = obj.end_at.astimezone(datetime_timezone.utc) - obj.start_at.astimezone(datetime_timezone.utc)
        return int(elapsed.total_seconds() // 60)


class TimezoneAwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        if isinstance(value, str):
            parsed = parse_datetime(value)
            if parsed and parsed.utcoffset() is None:
                raise ValidationError("Дата й час мають містити часовий пояс, наприклад Z або +03:00.")
        elif hasattr(value, "utcoffset") and value.utcoffset() is None:
            raise ValidationError("Дата й час мають містити часовий пояс.")
        return super().to_internal_value(value)


class StudySessionSerializer(serializers.ModelSerializer):
    task = serializers.PrimaryKeyRelatedField(queryset=Task.objects.none())
    task_title = serializers.CharField(source="task.title", read_only=True)
    subject_name = serializers.CharField(source="task.subject.name", read_only=True)
    subject_color = serializers.CharField(source="task.subject.color", read_only=True)
    plan_id = serializers.IntegerField(read_only=True, allow_null=True)
    start_at = TimezoneAwareDateTimeField()
    end_at = TimezoneAwareDateTimeField()
    duration_minutes = serializers.SerializerMethodField()
    actual_duration_minutes = serializers.IntegerField(read_only=True)

    class Meta:
        model = StudySession
        fields = (
            "id",
            "task",
            "task_title",
            "subject_name",
            "subject_color",
            "plan_id",
            "start_at",
            "end_at",
            "duration_minutes",
            "actual_duration_minutes",
            "status",
            "source",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "task_title",
            "subject_name",
            "subject_color",
            "plan_id",
            "duration_minutes",
            "actual_duration_minutes",
            "status",
            "source",
            "created_at",
            "updated_at",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["task"].queryset = Task.objects.filter(user=request.user)
        if isinstance(self.instance, StudySession) and self.instance.source == StudySession.Source.OPTIMIZER:
            self.fields["task"].read_only = True

    def validate(self, attrs):
        if self.instance and self.instance.source == StudySession.Source.OPTIMIZER and "task" in attrs:
            raise serializers.ValidationError({"task": "Для сесії навчального плану завдання змінити не можна."})
        task = attrs.get("task")
        user = self.context["request"].user
        if task and task.user_id != user.pk:
            raise serializers.ValidationError({"task": "Виберіть власне завдання."})

        if "start_at" in attrs or "end_at" in attrs:
            start_at = attrs.get("start_at", getattr(self.instance, "start_at", None))
            end_at = attrs.get("end_at", getattr(self.instance, "end_at", None))
            if start_at is not None and end_at is not None:
                elapsed = (end_at.astimezone(datetime_timezone.utc) - start_at.astimezone(datetime_timezone.utc)).total_seconds()
                if elapsed <= 0:
                    raise serializers.ValidationError({"end_at": "Час завершення має бути пізніше за початок."})
                if elapsed % (30 * 60):
                    raise serializers.ValidationError({"end_at": "Тривалість сесії має бути кратною 30 хвилинам."})
                profile = UserProfile.objects.filter(user_id=user.pk).first()
                timezone_name = profile.timezone if profile else settings.TIME_ZONE
                local_timezone = ZoneInfo(timezone_name)
                local_start, local_end = start_at.astimezone(local_timezone), end_at.astimezone(local_timezone)
                if local_start.minute not in (0, 30) or local_start.second or local_start.microsecond:
                    raise serializers.ValidationError({"start_at": "Початок сесії має припадати на 00 або 30 хвилин."})
                if local_end.minute not in (0, 30) or local_end.second or local_end.microsecond:
                    raise serializers.ValidationError({"end_at": "Кінець сесії має припадати на 00 або 30 хвилин."})
                if local_start.date() != local_end.date():
                    raise serializers.ValidationError({"end_at": "Сесія має завершитися в той самий локальний календарний день."})
                if profile and elapsed // 60 > profile.max_session_minutes:
                    raise serializers.ValidationError({"end_at": f"Одна сесія не може перевищувати {profile.max_session_minutes} хвилин."})
        return attrs

    def create(self, validated_data):
        return create_manual_session(self.context["request"].user, validated_data)

    def update(self, instance, validated_data):
        return update_study_session(self.context["request"].user, instance.pk, validated_data)

    def get_duration_minutes(self, obj):
        elapsed = obj.end_at.astimezone(datetime_timezone.utc) - obj.start_at.astimezone(datetime_timezone.utc)
        return int(elapsed.total_seconds() // 60)


class SessionCompletionSerializer(serializers.Serializer):
    actual_duration_minutes = serializers.IntegerField(min_value=1)


class SessionListFilterSerializer(serializers.Serializer):
    start = TimezoneAwareDateTimeField(required=False)
    end = TimezoneAwareDateTimeField(required=False)
    task = serializers.IntegerField(required=False, min_value=1)
    status = serializers.ChoiceField(required=False, choices=StudySession.Status.choices)

    def validate(self, attrs):
        start, end = attrs.get("start"), attrs.get("end")
        if bool(start) != bool(end):
            raise serializers.ValidationError("Параметри start та end потрібно передавати разом.")
        if start and end and end <= start:
            raise serializers.ValidationError({"end": "Кінець періоду має бути після його початку."})
        return attrs


class CalendarRangeSerializer(SessionListFilterSerializer):
    start = TimezoneAwareDateTimeField(required=True)
    end = TimezoneAwareDateTimeField(required=True)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if (attrs["end"] - attrs["start"]).days > 93:
            raise serializers.ValidationError({"end": "Період календаря не може перевищувати 93 дні."})
        return attrs


class CalendarEventSerializer(serializers.ModelSerializer):
    id = serializers.SerializerMethodField()
    title = serializers.CharField(source="task.title", read_only=True)
    start = serializers.DateTimeField(source="start_at", read_only=True)
    end = serializers.DateTimeField(source="end_at", read_only=True)
    backgroundColor = serializers.CharField(source="task.subject.color", read_only=True)
    borderColor = serializers.CharField(source="task.subject.color", read_only=True)
    textColor = serializers.SerializerMethodField()
    extendedProps = serializers.SerializerMethodField()

    class Meta:
        model = StudySession
        fields = ("id", "title", "start", "end", "backgroundColor", "borderColor", "textColor", "extendedProps")

    def get_id(self, obj):
        return str(obj.pk)

    def get_textColor(self, obj):
        color = obj.task.subject.color.lstrip("#")
        red, green, blue = (int(color[index:index + 2], 16) for index in (0, 2, 4))
        brightness = (red * 299 + green * 587 + blue * 114) / 1000
        return "#17243b" if brightness > 160 else "#ffffff"

    def get_extendedProps(self, obj):
        elapsed = obj.end_at.astimezone(datetime_timezone.utc) - obj.start_at.astimezone(datetime_timezone.utc)
        return {
            "session_id": obj.pk,
            "task_id": obj.task_id,
            "subject_name": obj.task.subject.name,
            "status": obj.status,
            "source": obj.source,
            "plan_id": obj.plan_id,
            "duration_minutes": int(elapsed.total_seconds() // 60),
            "actual_duration_minutes": obj.actual_duration_minutes,
            "notes": obj.notes,
        }


class StudyPlanListSerializer(serializers.ModelSerializer):
    session_count = serializers.SerializerMethodField()
    planned_minutes = serializers.SerializerMethodField()
    scheduled_task_count = serializers.SerializerMethodField()

    class Meta:
        model = StudyPlan
        fields = (
            "id",
            "start_date",
            "end_date",
            "status",
            "optimizer_status",
            "objective_value",
            "planned_minutes",
            "session_count",
            "scheduled_task_count",
            "created_at",
            "activated_at",
        )
        read_only_fields = fields

    def get_planned_minutes(self, obj):
        return obj.calculation_summary.get("total_planned_minutes", 0)

    def get_session_count(self, obj):
        if hasattr(obj, "session_count"):
            return obj.session_count
        return obj.sessions.count()

    def get_scheduled_task_count(self, obj):
        summary = obj.calculation_summary
        return len(summary.get("scheduled_tasks", [])) + len(summary.get("partially_scheduled_tasks", []))


class StudyPlanDetailSerializer(StudyPlanListSerializer):
    sessions = serializers.SerializerMethodField()
    calculation_summary = serializers.SerializerMethodField()
    optimization_settings = serializers.JSONField(read_only=True)

    class Meta(StudyPlanListSerializer.Meta):
        fields = StudyPlanListSerializer.Meta.fields + (
            "optimization_settings",
            "calculation_summary",
            "sessions",
        )

    def get_sessions(self, obj):
        sessions = obj.sessions.select_related("task").order_by("start_at", "id")
        return StudySessionPlanSerializer(sessions, many=True).data

    def get_calculation_summary(self, obj):
        return {key: value for key, value in obj.calculation_summary.items() if not key.startswith("_")}
