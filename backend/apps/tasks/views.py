from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import Count, Q, Sum, Value
from django.db.models.deletion import ProtectedError
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.pagination import DefaultResultsPagination
from apps.tasks.models import Task
from apps.tasks.serializers import TaskSerializer, TaskStatusSerializer
from apps.tasks.services import change_task_status, complete_task


class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    permission_classes = (IsAuthenticated,)
    pagination_class = DefaultResultsPagination
    filter_backends = (SearchFilter, OrderingFilter)
    search_fields = ("title", "description", "subject__name")
    ordering_fields = (
        "title",
        "deadline",
        "priority",
        "status",
        "created_at",
        "updated_at",
        "estimated_remaining_minutes",
    )
    ordering = ("deadline", "-priority", "id")

    def get_queryset(self):
        queryset = Task.objects.filter(user=self.request.user).select_related("subject").order_by(*self.ordering).annotate(
            study_session_count=Count("study_sessions", distinct=True),
            session_actual_minutes_total=Coalesce(
                Sum(
                    "study_sessions__actual_duration_minutes",
                    filter=Q(study_sessions__status="completed"),
                ),
                Value(0),
            ),
        )
        if self.action != "list":
            return queryset

        params = self.request.query_params
        subject_id = params.get("subject")
        if subject_id:
            try:
                parsed_subject_id = int(subject_id)
                if parsed_subject_id < 1:
                    raise ValueError
            except ValueError as exc:
                raise ValidationError({"subject": "Вкажіть коректний ID предмета."}) from exc
            queryset = queryset.filter(subject_id=parsed_subject_id)

        task_status = params.get("status")
        if task_status:
            if task_status not in Task.Status.values:
                raise ValidationError({"status": "Вкажіть допустимий статус завдання."})
            queryset = queryset.filter(status=task_status)

        priority = params.get("priority")
        if priority:
            try:
                parsed_priority = int(priority)
                if parsed_priority not in range(1, 6):
                    raise ValueError
            except ValueError as exc:
                raise ValidationError({"priority": "Пріоритет має бути від 1 до 5."}) from exc
            queryset = queryset.filter(priority=parsed_priority)

        overdue = params.get("overdue")
        if overdue:
            if overdue not in ("true", "false"):
                raise ValidationError({"overdue": "Вкажіть true або false."})
            if overdue == "true":
                queryset = queryset.filter(
                    deadline__lt=timezone.now(),
                ).exclude(status__in=(Task.Status.COMPLETED, Task.Status.ARCHIVED))
            else:
                now = timezone.now()
                queryset = queryset.filter(
                    Q(deadline__isnull=True)
                    | Q(deadline__gte=now)
                    | Q(status__in=(Task.Status.COMPLETED, Task.Status.ARCHIVED))
                )
        return queryset

    def perform_create(self, serializer):
        try:
            serializer.save(user=self.request.user)
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict) from exc
        except IntegrityError as exc:
            raise ValidationError({"detail": "Завдання не вдалося зберегти через конфлікт даних."}) from exc

    def perform_update(self, serializer):
        try:
            serializer.save()
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict) from exc
        except IntegrityError as exc:
            raise ValidationError({"detail": "Завдання не вдалося зберегти через конфлікт даних."}) from exc

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            instance.delete()
        except ProtectedError:
            return Response(
                {"detail": "Неможливо видалити завдання з навчальними сесіями. Історію сесій збережено."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=("post",), url_path="status")
    def status(self, request, *args, **kwargs):
        task = self.get_object()
        serializer = TaskStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = change_task_status(task, serializer.validated_data["status"])
        return Response(self.get_serializer(task).data)

    @action(detail=True, methods=("post",), url_path="complete")
    def complete(self, request, *args, **kwargs):
        task = complete_task(self.get_object())
        return Response(self.get_serializer(task).data)
