from datetime import time

from rest_framework import serializers

from apps.availability.models import AvailabilityException, AvailabilityRule


class AvailabilityRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AvailabilityRule
        fields = ("id", "weekday", "start_time", "end_time", "is_active")
        read_only_fields = ("id",)

    def validate(self, attrs):
        instance = self.instance
        for field_name in ("start_time", "end_time"):
            value = attrs.get(field_name, getattr(instance, field_name, None))
            if value is not None and (value.second or value.microsecond):
                raise serializers.ValidationError({field_name: "Час задається з точністю до хвилини."})
        return attrs


class AvailabilityExceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AvailabilityException
        fields = ("id", "date", "start_time", "end_time", "type", "description", "is_all_day")
        read_only_fields = ("id",)
        extra_kwargs = {
            "start_time": {"required": False},
            "end_time": {"required": False},
            "type": {"required": False},
        }

    def validate(self, attrs):
        instance = self.instance
        exception_type = attrs.get("type", getattr(instance, "type", None))
        is_all_day = attrs.get("is_all_day", getattr(instance, "is_all_day", False))
        if exception_type is None:
            raise serializers.ValidationError({"type": "Вкажіть тип винятку."})
        if is_all_day:
            if exception_type != AvailabilityException.Type.BLOCK:
                raise serializers.ValidationError({"is_all_day": "Повна недоступність має бути винятком типу block."})
            attrs["start_time"] = time.min
            attrs["end_time"] = time.max
            return attrs

        start_time = attrs.get("start_time", getattr(instance, "start_time", None))
        end_time = attrs.get("end_time", getattr(instance, "end_time", None))
        if start_time is None or end_time is None:
            raise serializers.ValidationError({"start_time": "Вкажіть початок і кінець доступного проміжку."})
        if end_time <= start_time:
            raise serializers.ValidationError({"end_time": "Час завершення має бути пізніше за початок."})
        if start_time.second or start_time.microsecond or end_time.second or end_time.microsecond:
            raise serializers.ValidationError({"start_time": "Час задається з точністю до хвилини."})
        return attrs


class AvailabilityPeriodQuerySerializer(serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()

    def validate(self, attrs):
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError({"end_date": "Кінець періоду має бути не раніше за його початок."})
        if (attrs["end_date"] - attrs["start_date"]).days > 365:
            raise serializers.ValidationError({"end_date": "Період не може перевищувати 366 календарних днів."})
        return attrs
