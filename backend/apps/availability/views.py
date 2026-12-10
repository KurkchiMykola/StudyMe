from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.availability.models import AvailabilityException, AvailabilityRule
from apps.availability.serializers import (
    AvailabilityExceptionSerializer,
    AvailabilityPeriodQuerySerializer,
    AvailabilityRuleSerializer,
)
from apps.availability.services import get_user_available_intervals
from apps.common.pagination import DefaultResultsPagination


def _save_with_user_lock(serializer, owner, overlap_error, **kwargs):
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=owner.pk)
        try:
            serializer.save(**kwargs)
        except DjangoValidationError as exc:
            raise ValidationError(getattr(exc, "message_dict", {"detail": exc.messages})) from exc
        except IntegrityError as exc:
            raise ValidationError({"start_time": overlap_error}) from exc


class AvailabilityRuleViewSet(viewsets.ModelViewSet):
    serializer_class = AvailabilityRuleSerializer
    permission_classes = (IsAuthenticated,)
    pagination_class = DefaultResultsPagination

    def get_queryset(self):
        return AvailabilityRule.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        self._save(serializer, self.request.user, user=self.request.user)

    def perform_update(self, serializer):
        self._save(serializer, self.request.user)

    def _save(self, serializer, owner, **kwargs):
        _save_with_user_lock(
            serializer,
            owner,
            "Правило з таким часом уже існує або перетинається з іншим.",
            **kwargs,
        )


class AvailabilityExceptionViewSet(viewsets.ModelViewSet):
    serializer_class = AvailabilityExceptionSerializer
    permission_classes = (IsAuthenticated,)
    pagination_class = DefaultResultsPagination

    def get_queryset(self):
        queryset = AvailabilityException.objects.filter(user=self.request.user)
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        if start_date or end_date:
            params = {key: value for key, value in (("start_date", start_date), ("end_date", end_date)) if value}
            if params:
                # Date filters may be used independently by clients; validate each
                # supplied value and only apply the corresponding boundary.
                date_serializer = _ExceptionDateFilterSerializer(data=params)
                date_serializer.is_valid(raise_exception=True)
                values = date_serializer.validated_data
                if values.get("start_date"):
                    queryset = queryset.filter(date__gte=values["start_date"])
                if values.get("end_date"):
                    queryset = queryset.filter(date__lte=values["end_date"])
                if values.get("start_date") and values.get("end_date") and values["end_date"] < values["start_date"]:
                    raise ValidationError({"end_date": "Кінець періоду має бути не раніше за його початок."})
        return queryset

    def perform_create(self, serializer):
        self._save(serializer, self.request.user, user=self.request.user)

    def perform_update(self, serializer):
        self._save(serializer, self.request.user)

    def _save(self, serializer, owner, **kwargs):
        _save_with_user_lock(
            serializer,
            owner,
            "Виняток перетинається з іншим винятком того самого типу.",
            **kwargs,
        )


class _ExceptionDateFilterSerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)


@api_view(("GET",))
@permission_classes((IsAuthenticated,))
def availability_slots(request):
    query = AvailabilityPeriodQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    start_date = query.validated_data["start_date"]
    end_date = query.validated_data["end_date"]
    intervals = get_user_available_intervals(request.user, start_date, end_date)
    profile = getattr(request.user, "profile", None)
    return Response(
        {
            "timezone": getattr(profile, "timezone", "Europe/Kyiv"),
            "start_date": start_date,
            "end_date": end_date,
            "total_minutes": sum(item.duration_minutes for item in intervals),
            "intervals": [
                {
                    "start_at": item.start_at.isoformat(),
                    "end_at": item.end_at.isoformat(),
                    "duration_minutes": item.duration_minutes,
                }
                for item in intervals
            ],
        },
        status=status.HTTP_200_OK,
    )
