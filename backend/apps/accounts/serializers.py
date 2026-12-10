from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers

from apps.accounts.models import UserProfile

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = (
            "timezone",
            "max_daily_minutes",
            "max_session_minutes",
            "default_priority_weight",
            "default_urgency_weight",
        )

    def validate(self, attrs):
        daily = attrs.get("max_daily_minutes", getattr(self.instance, "max_daily_minutes", 240))
        session = attrs.get("max_session_minutes", getattr(self.instance, "max_session_minutes", 90))
        if session > daily:
            raise serializers.ValidationError({"max_session_minutes": "Тривалість сесії не може перевищувати денне навантаження."})
        return attrs

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        try:
            instance.save()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return instance


class CurrentUserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "date_joined", "is_staff", "is_superuser", "profile")
        read_only_fields = ("id", "email", "date_joined", "is_staff", "is_superuser", "profile")


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    timezone = serializers.CharField(max_length=64, required=False)
    max_daily_minutes = serializers.IntegerField(min_value=1, max_value=1440, required=False)
    max_session_minutes = serializers.IntegerField(min_value=1, max_value=1440, required=False)
    default_priority_weight = serializers.DecimalField(max_digits=4, decimal_places=3, min_value=0, max_value=1, required=False)
    default_urgency_weight = serializers.DecimalField(max_digits=4, decimal_places=3, min_value=0, max_value=1, required=False)

    def validate(self, attrs):
        profile = self.context["profile"]
        daily = attrs.get("max_daily_minutes", profile.max_daily_minutes)
        session = attrs.get("max_session_minutes", profile.max_session_minutes)
        if session > daily:
            raise serializers.ValidationError({"max_session_minutes": "Тривалість сесії не може перевищувати денне навантаження."})
        priority_weight = attrs.get("default_priority_weight", profile.default_priority_weight)
        urgency_weight = attrs.get("default_urgency_weight", profile.default_urgency_weight)
        if priority_weight + urgency_weight != 1:
            raise serializers.ValidationError({"default_urgency_weight": "Сума ваг має дорівнювати 1."})
        if "timezone" in attrs:
            profile.timezone = attrs["timezone"]
            try:
                profile.clean_fields(exclude=("user",))
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.message_dict) from exc
        return attrs

    def update(self, user, validated_data):
        profile = self.context["profile"]
        for field in ("first_name", "last_name"):
            if field in validated_data:
                setattr(user, field, validated_data[field])
        profile_fields = {
            "timezone",
            "max_daily_minutes",
            "max_session_minutes",
            "default_priority_weight",
            "default_urgency_weight",
        }
        for field in profile_fields & validated_data.keys():
            setattr(profile, field, validated_data[field])
        try:
            with transaction.atomic():
                if "first_name" in validated_data or "last_name" in validated_data:
                    user.save(update_fields=("first_name", "last_name"))
                if profile_fields & validated_data.keys():
                    profile.save()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return user


class RegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150, allow_blank=True, required=False, default="")
    last_name = serializers.CharField(max_length=150, allow_blank=True, required=False, default="")
    password = serializers.CharField(write_only=True, trim_whitespace=False, min_length=8)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("Користувач із цією електронною поштою вже існує.")
        return normalized

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Паролі не збігаються."})
        candidate = User(email=attrs["email"], first_name=attrs.get("first_name", ""), last_name=attrs.get("last_name", ""))
        try:
            password_validation.validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        try:
            with transaction.atomic():
                user = User.objects.create_user(password=password, **validated_data)
                UserProfile.objects.create(user=user)
        except IntegrityError as exc:
            raise serializers.ValidationError({"email": "Користувач із цією електронною поштою вже існує."}) from exc
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": "Поточний пароль неправильний."})
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Паролі не збігаються."})
        try:
            password_validation.validate_password(attrs["new_password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)}) from exc
        return attrs
